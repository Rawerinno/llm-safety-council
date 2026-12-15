"""Bounded JSON parsing for local requests and model outputs."""
import json,math

def unique_object(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError('Duplicate JSON key.')
        result[k]=v
    return result

def finite_float(s):
    v=float(s)
    if not math.isfinite(v):raise ValueError('Non-finite JSON value.')
    return v

def reject_constant(s):raise ValueError('Non-finite JSON value.')

def loads(raw):
    try:
        value=json.loads(raw,object_pairs_hook=unique_object,parse_float=finite_float,parse_constant=reject_constant)
        stack=[(value,0)]
        while stack:
            x,depth=stack.pop()
            if depth>32:raise ValueError('JSON nesting exceeds 32 levels.')
            if isinstance(x,str):x.encode('utf-8')
            elif isinstance(x,dict):stack.extend((v,depth+1) for v in x.values());stack.extend((k,depth+1) for k in x)
            elif isinstance(x,list):stack.extend((v,depth+1) for v in x)
        return value
    except (RecursionError,UnicodeError) as exc:raise ValueError('Invalid JSON encoding or nesting.') from exc
