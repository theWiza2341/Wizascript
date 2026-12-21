# Boot any Deltacards checkout the way the DC Editor does in Pyodide (glue.py), but in CPython.
#   G = wzboot.boot('/path/to/deltacards')  -> the glue namespace (WZ_CATALOG, wz_lib_list, wz_lib_card, ...)
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
GLUE = os.environ.get('WZ_GLUE', os.path.join(HERE, 'glue.py'))


def boot(dc_root, patches=('cards_events',)):
    dc_root = os.path.abspath(dc_root)
    sys.path.insert(0, HERE)
    sys.path.insert(0, dc_root)
    import dsl2ir, pyreact, aura, ports, wz_ir_ext  # noqa: F401
    for short, mod in (('wz_dsl2ir', dsl2ir), ('wz_pyreact', pyreact), ('wz_aura', aura), ('wz_ports', ports)):
        sys.modules[short] = mod
    src = open(GLUE).read().replace("'/dc'", repr(dc_root)).replace("'/dc/'", repr(dc_root + '/'))
    keep = tuple('deltacards.content.cards.' + p for p in patches)
    old = "('deltacards.content.cards.cards_live', 'deltacards.content.cards.cards_events')"
    assert old in src
    src = src.replace(old, repr(keep))
    G = {'__name__': 'wz_glue'}
    exec(compile(src, GLUE, 'exec'), G)
    return G
