"""Dependency-free Okapi BM25 and reciprocal rank fusion."""
import math
import re
import unicodedata
from collections import Counter,defaultdict

def tokenize(value):
    return re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",value).casefold())

def bm25(query,corpus,k1=1.5,b=0.75):
    """Corpus yields (id, content). Retain only query term counts, not source text."""
    terms=set(tokenize(query))
    if not terms:return []
    df=Counter(); matches=[]; total=0; n=0
    for key,content in corpus:
        words=tokenize(content)
        length=len(words);total+=length;n+=1
        freq=Counter(word for word in words if word in terms)
        if freq:
            df.update(freq.keys())
            matches.append((key,length,freq))
    if not n or not total:return []
    average=total/n
    idf={term:math.log1p((n-f+.5)/(f+.5)) for term,f in df.items()}
    ranked=[]
    for key,length,freq in matches:
        norm=k1*(1-b+b*length/average)
        score=sum(idf[t]*f*(k1+1)/(f+norm) for t,f in freq.items())
        ranked.append((key,score))
    return sorted(ranked,key=lambda item:(-item[1],str(item[0])))

def rrf(lists,k=60,weights=None):
    """Rank is 1-based. Merge by stable chunk identity, never compare raw scores."""
    weights=weights or [1.0]*len(lists)
    scores=defaultdict(float)
    for items,weight in zip(lists,weights):
        seen=set()
        for rank,key in enumerate(items,1):
            if key in seen:continue
            seen.add(key)
            scores[key]+=weight/(k+rank)
    return sorted(scores.items(),key=lambda item:(-item[1],str(item[0])))
