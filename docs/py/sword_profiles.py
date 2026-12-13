"""Faceted blades in tip-to-pommel space for the legacy MDX800 exporters."""


def section(rows, project):
    """A closed, ridged sweep. Each row gives center offset, length, width, depth and V."""
    points, faces, coords = [], [], []
    prev = []
    for x, z, w, h, v in rows:
        ring = [(x-w,0,.31), (x,h,.5), (x+w,0,.69), (x,-h,.5)] if w else [(x,0,.5)]
        current = []
        for u,d,s in ring:
            current.append((len(points),(s,v)))
            points.append(project(u,d,z))
        if prev:
            for j in range(4):
                pair = [prev[j % len(prev)],prev[(j+1) % len(prev)],
                        current[(j+1) % len(current)],current[j % len(current)]]
                # A single end vertex produces a triangle at the tip.
                face = dict(pair)
                faces.append(tuple(face))
                coords.append(list(face.values()))
        prev = current
    return points, faces, coords


def sword_parts(project, width, guard, back_swept=False):
    """Full width and guard span as fractions of length, independent of world scale."""
    w = width/2
    blade = section([(0,0,0,0,.045), (0,.097,w*.69,w*.25,.145),
                     (0,.57,w*.92,w*.33,.55), (0,.758,w,w*.36,.697),
                     (0,.784,0,0,.73)],project)
    grip = section([(0,.73,0,0,.71),(0,.772,.014,.011,.738),
                    (0,.936,.01,.009,.892),(0,.959,.02,.014,.93),
                    (0,1,0,0,.964)],project)
    wings = []
    for side in (-1,1):
        g = guard*.5*side
        wings.append(section([(g,.69 if back_swept else .808,0,0,.75),
                              (.56*g,.762,.012,.009,.742),(.21*g,.773,.019,.012,.738),
                              (0,.806,0,0,.761)], project))
    return blade, grip, *wings
