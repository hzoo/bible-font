import heapq
from collections import Counter,defaultdict
def compress(stage,seqs,depth,limit,least,ceiling):
    sym=[];ends=[]
    for s in seqs: sym.extend(s);sym.append(None);ends.append(len(sym))
    n=len(sym);prv=list(range(-1,n-1));nxt=list(range(1,n+1))
    where=defaultdict(set)
    for i in range(n-1):
        a,b=sym[i],sym[i+1]
        if a is not None and b is not None: where[a,b].add(i)
    order={}
    def key(p): return order.setdefault(p,len(order))
    heap=[(-len(o),key(p),p) for p,o in where.items() if len(o)>=least];heapq.heapify(heap)
    rules={}
    while heap and len(rules)<limit:
        c,_,p=heapq.heappop(heap)
        live=where.get(p)
        if not live or len(live)<least: continue
        if len(live)!=-c: heapq.heappush(heap,(-len(live),key(p),p));continue
        a,b=p;d=1+max(depth[a],depth[b])
        if d>ceiling: continue
        name=(stage,len(rules));grew=Counter()
        for i in sorted(live):
            if sym[i]!=a: continue
            j=nxt[i]
            if j>=n or sym[j]!=b: continue
            h,k=prv[i],nxt[j]
            if h>=0 and sym[h] is not None:
                where[sym[h],a].discard(h);q=(sym[h],name);where[q].add(h);grew[q]+=1
            if k<n and sym[k] is not None:
                where[b,sym[k]].discard(j);q=(name,sym[k]);where[q].add(i);grew[q]+=1
            sym[i]=name;sym[j]=False;nxt[i]=k
            if k<n: prv[k]=i
        where.pop(p,None);rules[name]=p;depth[name]=d
        for q in grew:
            if len(where[q])>=least: heapq.heappush(heap,(-len(where[q]),key(q),q))
    out=[];cur=[]
    for s in sym:
        if s is None: out.append(cur);cur=[]
        elif s is not False: cur.append(s)
    return out,rules
