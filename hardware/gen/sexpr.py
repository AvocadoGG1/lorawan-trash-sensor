"""Minimal S-expression reader/writer for KiCad files.

Atoms are kept as raw strings (quoted atoms keep their quotes), lists are
Python lists. That is enough to copy symbols out of the KiCad libraries and
to emit schematic files.
"""
import re

_TOK = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')


def parse(text):
    stack = [[]]
    for m in _TOK.finditer(text):
        t = m.group(0)
        if t == "(":
            node = []
            stack[-1].append(node)
            stack.append(node)
        elif t == ")":
            stack.pop()
        else:
            stack[-1].append(t)
    return stack[0][0]


def q(s):
    """Quote a Python string as a KiCad string atom."""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def unq(a):
    if isinstance(a, str) and len(a) >= 2 and a[0] == '"' and a[-1] == '"':
        return a[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return a


def _first_list(node):
    for i, c in enumerate(node):
        if isinstance(c, list):
            return i
    return len(node)


def dump(node, indent=0):
    """Serialise with one child list per line (KiCad style, tabs)."""
    pad = "\t" * indent
    if not isinstance(node, list):
        return pad + node
    fl = _first_list(node)
    if fl == len(node):
        return pad + "(" + " ".join(node) + ")"
    out = [pad + "(" + " ".join(node[:fl])]
    for c in node[fl:]:
        out.append(dump(c, indent + 1))
    out.append(pad + ")")
    return "\n".join(out)


def find(node, key):
    """First child list whose head is `key`."""
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def find_all(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]
