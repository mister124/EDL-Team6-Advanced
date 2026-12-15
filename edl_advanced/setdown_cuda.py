"""CUDA graph for the fixed-shape, one-step gSDE SAC updates in the face landing run."""

import torch
from torch.nn import functional as F
from stable_baselines3.common.utils import polyak_update


def update(model, batch):
    """One SB3 SAC update, keeping losses on device so graph capture never waits on .item()."""
    actor, critic = model.actor, model.critic
    actor.reset_noise()
    actions, logp = actor.action_log_prob(batch.observations)
    logp = logp.reshape(-1, 1)
    alpha = model.log_ent_coef.detach().exp()
    alpha_loss = -(model.log_ent_coef * (logp + model.target_entropy).detach()).mean()
    model.ent_coef_optimizer.zero_grad(set_to_none=True)
    alpha_loss.backward()
    model.ent_coef_optimizer.step()

    with torch.no_grad():
        next_actions, next_logp = actor.action_log_prob(batch.next_observations)
        values = torch.cat(model.critic_target(batch.next_observations, next_actions), dim=1)
        next_q = values.min(dim=1, keepdim=True).values - alpha * next_logp.reshape(-1, 1)
        target = batch.rewards + (1 - batch.dones) * model.gamma * next_q
    qs = critic(batch.observations, batch.actions)
    critic_loss = .5 * sum(F.mse_loss(q, target) for q in qs)
    critic.optimizer.zero_grad(set_to_none=True)
    critic_loss.backward()
    critic.optimizer.step()

    q_pi = torch.cat(critic(batch.observations, actions), dim=1).min(dim=1, keepdim=True).values
    actor_loss = (alpha * logp - q_pi).mean()
    actor.optimizer.zero_grad(set_to_none=True)
    actor_loss.backward()
    actor.optimizer.step()
    polyak_update(critic.parameters(), model.critic_target.parameters(), model.tau)
    return torch.stack([alpha_loss.detach(), critic_loss.detach(), actor_loss.detach()])


class CudaUpdates:
    """ParallelRollouts owns this adapter. The actor and serialized model remain standard SB3."""

    def __init__(self, model):
        if (model.device.type != "cuda" or model.target_update_interval != 1 or model.batch_norm_stats
                or model.ent_coef_optimizer is None or not model.use_sde or model.n_steps != 1
                or model.get_vec_normalize_env() is not None):
            raise ValueError("Expected the standard setdown CUDA SAC configuration")
        self.model = model
        self.actor = model.actor
        self.batch_size = model.batch_size
        self.learning_starts = model.learning_starts
        # Rollout gSDE also uses actor.log_std. Its autograd accumulator must live on
        # the same non-default stream as the backward pass during graph capture.
        self.stream = torch.cuda.current_stream()
        if self.stream == torch.cuda.default_stream():
            raise ValueError("Initialize and run the teacher on a dedicated CUDA stream")
        self.graph = self.rate = None
        self.replays = 0
        self.warmup = 3

    @property
    def num_timesteps(self):
        return self.model.num_timesteps

    def capture(self, batch):
        self.batch = batch
        self.graph = torch.cuda.CUDAGraph()
        # Normal's optional tensor-to-bool checks synchronize the host and cannot be captured.
        # Keep validation on for ordinary rollout inference and check the captured losses.
        distribution = torch.distributions.Distribution
        validate = distribution._validate_args
        try:
            distribution.set_default_validate_args(False)
            with torch.cuda.graph(self.graph, stream=self.stream):
                self.losses = update(self.model, self.batch)
        finally:
            distribution.set_default_validate_args(validate)

    def train(self, gradient_steps, batch_size):
        model = self.model
        model.policy.set_training_mode(True)
        if self.rate != model.learning_rate:
            self.graph = None  # the Python scalar learning rate is captured in the graph
            self.rate = model.learning_rate
            for optimizer in (model.actor.optimizer, model.critic.optimizer, model.ent_coef_optimizer):
                for group in optimizer.param_groups:
                    group.update(lr=self.rate, capturable=True, fused=True, foreach=False)
        current = torch.cuda.current_stream()
        self.stream.wait_stream(current)
        with torch.cuda.stream(self.stream):
            for _ in range(gradient_steps):
                batch = model.replay_buffer.sample(batch_size)
                if self.warmup:
                    # These are real, counted updates. Recording a graph does not run it.
                    self.losses = update(model, batch)
                    self.warmup -= 1
                else:
                    if self.graph is None:
                        self.capture(batch)
                    else:
                        for dest, source in zip(self.batch, batch, strict=True):
                            if dest is not None:
                                dest.copy_(source)
                    self.graph.replay()
                    self.replays += 1
                model._n_updates += 1
        current.wait_stream(self.stream)
        if model._n_updates % 256 < gradient_steps and not torch.isfinite(self.losses).all():
            raise FloatingPointError("Non-finite CUDA SAC loss")
