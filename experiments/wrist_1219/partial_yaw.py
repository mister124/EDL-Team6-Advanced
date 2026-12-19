"""Offline candidate for an ambiguous blue cube. No ROS, motion or state updates."""
import math
import cv2
import numpy as np
from scripts.hardware.estimate_cube_yaw import H


def recover(mask, origin, previous_deg, age_ms, center_m, homography=H):
    """Return degrees modulo 90, or None. Reference must be a direct detection."""
    if previous_deg is None or not math.isfinite(previous_deg) or not 0 < age_ms <= 200:
        return None
    if np.shape(center_m) != (2,) or not np.all(np.isfinite(center_m)):
        return None
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)
    if not contours or cv2.contourArea(contours[0]) < 60:
        return None
    if len(contours)>1 and cv2.contourArea(contours[1]) > 0.15*cv2.contourArea(contours[0]):
        return None
    c = contours[0]
    x,y,w,h = cv2.boundingRect(c)
    if min(x,y) < 1 or x+w>=mask.shape[1] or y+h>=mask.shape[0]:
        return None
    p = cv2.perspectiveTransform(np.float32(c + origin), homography).reshape(-1,2)*1000
    rect = cv2.minAreaRect(p)
    a,b = rect[1]
    if min(a,b)<17 or max(a,b)>35 or cv2.contourArea(p)<240:
        return None
    # A finger may cut a notch into the square. A triangle with the
    # same visible area has no supporting corners across that notch.
    fill = cv2.contourArea(p)/(a*b)
    if fill < .56 and (fill < .40 or cv2.contourArea(cv2.convexHull(p))/(a*b)<.72):
        return None
    if min(a,b)/max(a,b)<.68:
        return None
    if np.linalg.norm(np.asarray(rect[0])-np.asarray(center_m)*1000)>6:
        return None
    # Fit visible border points in the board plane. Do not return the reference angle.
    u = math.radians(previous_deg)
    axes = np.array([[math.cos(u),math.sin(u)],[-math.sin(u),math.cos(u)]])
    xy = (p - rect[0]) @ axes.T
    estimates = []
    for j in (0,1):
        sides = []
        for sign in (-1,1):
            offset = xy[:,1-j]*sign
            strip = offset.max()
            if not 9 <= strip <= 18:
                continue
            points = xy[offset >= strip-1.65]
            if len(points)<6:
                continue
            z = points[:,j]
            if np.ptp(z)<10 or np.diff(np.sort(z)).max()>13:
                continue
            vx,vy,_,_ = cv2.fitLine(points.astype(np.float32),cv2.DIST_L2,0,0.01,0.01).ravel()
            angle = (math.degrees(math.atan2(vy,vx))-90*j+90)%180-90
            if abs(angle)<=6:
                sides.append(angle)
        if not sides:
            return None
        estimates.extend(sides)
    if max(estimates)-min(estimates)>6:
        return None
    return (previous_deg + sum(estimates)/len(estimates)+45)%90-45


def fallback(frame, bbox, stamp_ns, reference, *, on_board):
    """Offline only. Call on missing yaw with a current blue-cube detection.

    reference = (stamp_ns, board_xy_m, yaw_rad) from an unoccluded direct
    observation. Never update the reference from a fallback. Use raw camera
    board coordinates before rotating into the policy frame.
    """
    if not on_board or reference is None or bbox is None or frame.shape != (480,640,3):
        return None
    previous_ns, center_m, yaw = reference
    if yaw is None or type(stamp_ns) is not int or type(previous_ns) is not int:
        return None
    x1,y1,x2,y2 = bbox
    if not (0 <= x1 < x2 <= 640 and 0 <= y1 < y2 <= 480):
        return None
    u,v = round((x1+x2)/2),round((y1+y2)/2)
    if not (22 <= u < 618 and 22 <= v < 458):
        return None
    loc = H @ [u,v,1.]
    if np.shape(center_m) != (2,) or np.linalg.norm(loc[:2]/loc[2]-center_m) > .006:
        return None
    roi = frame[v-22:v+23,u-22:u+23]
    mask = cv2.inRange(cv2.cvtColor(roi,cv2.COLOR_BGR2HSV),(88,80,45),(124,255,255))
    angle = recover(mask,(u-22,v-22),math.degrees(yaw),
                    (stamp_ns-previous_ns)/1e6,center_m)
    return None if angle is None else math.radians(angle)
