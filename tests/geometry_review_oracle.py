"""Exact, independent signed area oracle for line and Bezier Canvas rings."""
from fractions import Fraction
from math import comb

def coords(args,grid):
    if len(args)%2:
        raise ValueError("odd coordinate count")
    return [tuple(Fraction(str(v))*grid for v in args[i:i+2])
            for i in range(0,len(args),2)]

def segment_area(points):
    # Convert Bernstein controls to polynomial coefficients by expanding
    # (1-t)**(n-i), then integrate x*y' - y*x' exactly.
    n=len(points)-1
    x=[Fraction(0)]*(n+1);y=x[:]
    for i,(px,py) in enumerate(points):
        for j in range(n-i+1):
            k=comb(n,i)*comb(n-i,j)*(-1)**j
            x[i+j]+=px*k;y[i+j]+=py*k
    return sum((x[i]*y[j]-y[i]*x[j])*Fraction(j,2*(i+j))
               for i in range(n+1) for j in range(1,n+1))

def ring_area(commands,grid):
    if not commands or commands[0]["op"]!="moveTo" or commands[-1]["op"]!="closePath":
        raise ValueError("expected one closed ring")
    (start,)=coords(commands[0]["args"],grid)
    current=start;area=Fraction(0)
    degrees={"lineTo":1,"quadraticCurveTo":2,"bezierCurveTo":3}
    for op in commands[1:-1]:
        degree=degrees[op["op"]]
        controls=coords(op["args"],grid)
        if len(controls)!=degree:
            raise ValueError("wrong control count")
        area+=segment_area([current,*controls]);current=controls[-1]
    if commands[-1]["args"]:
        raise ValueError("unexpected closePath arguments")
    return area+segment_area([current,start])
