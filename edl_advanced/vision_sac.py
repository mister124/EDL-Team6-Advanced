"""Training-only safeguards for SAC updates from a distilled camera actor."""

import torch
from torch.nn import functional as F
from stable_baselines3.common.utils import polyak_update


CRITIC_LR = .0003
PREFIT_UPDATES = 512
MAX_LOGIT_RMS = .002


def warmup_steps(steps, workers):
    block = 8 * workers
    return max(1, min(1536, steps // 4) // block) * block


def prefit_critics(model, updates=PREFIT_UPDATES):
    """Learn soft Bellman targets from the student's own first transitions before updating its actor."""
    buffer = model.replay_buffer
    if updates < 1 or buffer.full or not buffer.size() or model._n_updates or model.n_steps != 1:
        raise ValueError("Expected a fresh one-step camera replay before any joint SAC updates")

    def rows(array):
        return torch.as_tensor(array[:buffer.size()], device=model.device).flatten(0, 1)

    obs, actions, next_obs = map(rows, (buffer.observations, buffer.actions, buffer.next_observations))
    rewards = rows(buffer.rewards).unsqueeze(1)
    done = (rows(buffer.dones) * (1 - rows(buffer.timeouts))).unsqueeze(1)
    ends = torch.where(done[:, 0] > 0)[0]
    # Include sparse endings more often during prefit only. Online SAC samples uniformly.
    extra = model.batch_size // 8 if len(ends) else 0
    optimizer = model.critic.optimizer
    for group in optimizer.param_groups:
        group["lr"] = CRITIC_LR
    for _ in range(updates):
        ids = torch.randint(len(obs), (model.batch_size,), device=model.device)
        if extra:
            ids[:extra] = ends[torch.randint(len(ends), (extra,), device=model.device)]
        with torch.no_grad():
            model.actor.reset_noise()
            following, logp = model.actor.action_log_prob(next_obs[ids])
            q = torch.cat(model.critic_target(next_obs[ids], following), dim=1).amin(1, keepdim=True)
            soft = q - model.log_ent_coef.exp() * logp[:, None]
            target = rewards[ids] + (1 - done[ids]) * model.gamma * soft
        loss = .5 * sum(F.mse_loss(value, target) for value in model.critic(obs[ids], actions[ids]))
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        polyak_update(model.critic.parameters(), model.critic_target.parameters(), model.tau)
    if not torch.isfinite(loss):
        raise FloatingPointError("Nonfinite critic prefit loss")
    return obs, {"replay_rows": len(obs), "terminal_rows": len(ends), "extra_terminal_per_batch": extra,
                 "critic_only_updates": updates, "last_critic_loss": loss.item()}


class HeadConstraint:
    """Limit drift on fixed warmup camera inputs. Never consulted during inference."""

    @torch.no_grad()
    def __init__(self, actor, observations):
        if any(p.requires_grad for p in actor.latent_pi.parameters()):
            raise ValueError("The distilled feature extractor must be frozen")
        self.features = actor.latent_pi(observations)
        self.head = actor.mu[0]
        self.weight = self.head.weight.clone()
        self.bias = self.head.bias.clone()

    @torch.no_grad()
    def project(self):
        # Before clipping/tanh the output is linear in the head parameters.
        # One common scale preserves the SAC direction across all six axes.
        dw, db = self.head.weight - self.weight, self.head.bias - self.bias
        rms = F.linear(self.features, dw, db).square().mean(0).sqrt().max().item()
        if not 0 <= rms < float("inf"):
            raise FloatingPointError("Nonfinite SAC head change")
        scale = MAX_LOGIT_RMS / max(rms, MAX_LOGIT_RMS)
        if scale < 1.:
            self.head.weight.copy_(self.weight + scale * dw)
            self.head.bias.copy_(self.bias + scale * db)
        return {"unconstrained_max_axis_logit_rms": rms, "scale": scale}
