"""
getTuplePathInObjTree gives the same answers as before it stopped walking down from the root at every node.

The old search is kept here, word for word less its comments, as the thing to compare with: on random trees with duplicates, pointers to duplicates, equal keys with other
instances, empty and missing branches. Run: python3 tree_path_search_selftest.py
"""
import random
import sys
import time

from objectTreeManagerDecorators import managerObject


class Tree:
    getBranchNode = managerObject.getBranchNode
    getTuplePathInObjTree = managerObject.getTuplePathInObjTree

    def old(self, instanceTuple, traversalList=[]):
        branch = self.getBranchNode(traversalList=traversalList)
        if branch == None:
            return None
        path = None
        for branchTuple in branch.keys():
            if branchTuple[0] == instanceTuple[0] and branchTuple[1] == instanceTuple[1]:
                if type(branchTuple[2]) == tuple:
                    return branchTuple[2]
                elif branchTuple[2] == instanceTuple[2]:
                    traversalList = traversalList + [branchTuple]
                    return traversalList
        for branchTuple in branch.keys():
            path = self.old(traversalList=traversalList + [branchTuple], instanceTuple=instanceTuple)
            if path != None:
                return path
        return path


class Thing:
    pass


def tree(rng, nodes):
    t = Tree()
    t.objectTree = {}
    places, tuples = [([], t.objectTree)], []
    for _ in range(nodes):
        path, at = rng.choice(places)
        key = ('C%d' % rng.randrange(6), (('id', rng.randrange(max(nodes // 3, 2))),))
        kind = rng.random()
        third = tuple(rng.choice(places)[0]) if kind < 0.2 else rng.choice(tuples)[2] if kind < 0.3 and tuples else Thing()
        node = (key[0], key[1], third)
        if node in at:
            continue
        below = None if kind < 0.2 and rng.random() < 0.5 else {}
        at[node] = below
        tuples.append(node)
        if below is not None:
            places.append((path + [node], below))
    return t, tuples, [p for p, _ in places]


rng, asked, bad = random.Random(7), 0, 0
for _ in range(300):
    t, tuples, paths = tree(rng, rng.randrange(1, 60))
    wanted = tuples + [(a[0], a[1], Thing()) for a in tuples[:10]] + [('none', (('id', 1),), Thing())]
    for w in wanted:
        for start in [[]] + rng.sample(paths, min(3, len(paths))):
            a, b = t.old(w, list(start)), t.getTuplePathInObjTree(w, list(start))
            asked += 1
            bad += not (type(a) is type(b) and a == b)
print('%s: %d searches on random trees answered as before, %d not' % ('FAIL' if bad else 'PASS', asked - bad, bad))
t, tuples, _ = tree(rng, 4000)
nowhere = [('none', (('id', i),), Thing()) for i in range(20)]
took = []
for f in (t.old, t.getTuplePathInObjTree):
    s = time.perf_counter()
    for w in nowhere:
        f(w)
    took.append(time.perf_counter() - s)
print('INFO: looking in vain through 4000 nodes: %.2f ms before, %.2f ms now' % tuple(1000 * x / len(nowhere) for x in took))
sys.exit(1 if bad else 0)
