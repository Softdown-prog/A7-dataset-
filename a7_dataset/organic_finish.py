"""Versioned organic refinement helpers. Historical render paths do not call these."""
import numpy as np

def local_normals(height, parts, step):
    """Differences inside the same visible surface; avoid cross-layer height spikes."""
    p=np.pad(parts,1,constant_values=0)
    h=np.pad(height,1,mode="edge")
    center=h[1:-1,1:-1]
    def derivative(lo,hi,lo_ids,hi_ids):
        a=(parts>0)&(lo_ids==parts)
        b=(parts>0)&(hi_ids==parts)
        return np.where(a&b,(hi-lo)/(2*step),
                        np.where(b,(hi-center)/step,np.where(a,(center-lo)/step,0.)))
    dx=derivative(h[1:-1,:-2],h[1:-1,2:],p[1:-1,:-2],p[1:-1,2:])
    dy=derivative(h[:-2,1:-1],h[2:,1:-1],p[:-2,1:-1],p[2:,1:-1])
    normal=np.stack((-dx,-dy,np.ones_like(height)),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    return normal

def contact_factor(height,parts,depth):
    """Restrained screen-space contact darkening, not physical cast shadows."""
    n=height.shape[0]
    p=np.pad(parts,2,constant_values=0)
    h=np.pad(height,2,constant_values=0)
    loss=np.zeros_like(height)
    for dy,dx,weight in ((-1,0,1),(1,0,1),(0,-1,1),(0,1,1),
                         (-2,0,.5),(2,0,.5),(0,-2,.5),(0,2,.5)):
        neighbor=p[2+dy:2+dy+n,2+dx:2+dx+n]
        level=h[2+dy:2+dy+n,2+dx:2+dx+n]
        gap=np.where((parts>0)&(neighbor>0)&(neighbor!=parts),
                     np.maximum(0,level-height)/depth,0)
        loss=np.maximum(loss,weight*gap)
    return 1-.24*np.clip(loss*3,0,1)
