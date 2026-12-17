"""V6 standing pose. All section coordinates and offsets are millimetres."""
from math import radians, sin, cos, exp
from mathutils import Vector

ANKLE, KNEE, HIP = 150, 545, 1019
SHIN_GAIN, THIGH_GAIN = 16, 20
LIFT = SHIN_GAIN + THIGH_GAIN

def fraction(z, low, high):
    return max(0, min(1, (z-low)/(high-low)))

def raised(z):
    return z+SHIN_GAIN*fraction(z,ANKLE,KNEE)+THIGH_GAIN*fraction(z,KNEE,HIP)

def leg_point(p, side):
    # Looking at the figure, +X is the planted leg. Keep the instep and heel
    # rigid, then guide each shin and thigh through its own joint centres.
    x,y,z=p
    shin=fraction(z,ANKLE,KNEE)
    thigh=fraction(z,KNEE,HIP)
    if side>0:
        ankle,knee,hip=(58,-94),(91,-66),(142,-3)
        yaw=radians(9)
    else:
        ankle,knee,hip=(-132,149),(-82,25),(-56,13)
        yaw=radians(-23)
    cx=ankle[0]+(knee[0]-ankle[0])*shin+(hip[0]-knee[0])*thigh
    cy=ankle[1]+(knee[1]-ankle[1])*shin+(hip[1]-knee[1])*thigh
    cx+=side*2*exp(-((z-808)/103)**2)
    return Vector((cx+x*cos(yaw)-y*sin(yaw),cy+y*cos(yaw)+x*sin(yaw),raised(z)))
