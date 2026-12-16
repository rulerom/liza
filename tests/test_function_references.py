"""CB1 typed references, call-site checks and native lowering."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from liza.backend import llvm
from liza.frontend import CompileError, Parser
from liza.ir import lower, dump
from liza.modules import load_program


def compile_source(source):
    return lower(Parser(source).parse())


EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/function_references.liza'
SQUARE = 'fn square(x:u32)->u32 {return x*x}\n'
STATE = '''struct State {n:u32}
fn inc(borrow mut s:State,x:u32)->u32 {s.n=s.n+x;return s.n}
fn read(borrow s:State)->u32 {return s.n}
'''


class References(unittest.TestCase):
    def test_ir(self):
        module = lower(load_program(EXAMPLE))
        data = json.loads(dump(module))
        ops = [op for f in module for b in f.blocks for op in b.operations]
        ref = next(op for op in ops if op.op == 'function.ref')
        self.assertTrue(ref.callee.endswith('.square'))
        self.assertTrue(data['type_properties'][ref.type]['implicit_copy'])
        calls = [op for op in ops if op.op == 'call.indirect']
        self.assertEqual(len(calls), 2)
        for op in calls:
            self.assertEqual(op.source_type, ref.type)
            self.assertEqual(op.parameter_modes, ['value', 'value'])
            self.assertTrue(op.may_trap)
        self.assertIn('call i32 %p0(i32 %p1)', llvm(module))

    def test_effect_sets(self):
        program = '''fn effect(x:u32)->u32:io,alloc {return x}
fn run(f:fn(u32)->u32:alloc,io,x:u32)->u32:io,alloc {return f(x)}
fn main()->u32:io,alloc {return run(effect,4)}'''
        module = compile_source(program)
        op = next(op for f in module for b in f.blocks for op in b.operations if op.op == 'call.indirect')
        self.assertEqual(set(op.effect_contract.split(',')), {'io', 'alloc'})
        with self.assertRaisesRegex(CompileError, 'alloc'):
            compile_source(program.replace('io,alloc {return f', 'io {return f'))

    def test_rejections(self):
        for body in [
            'f:fn(u32)->u32=0', 'f:fn(u32)->u32=None', 'f=main',
            'f:fn(u64)->u32=square', 'f:fn(u32)->u64=square',
            'f:fn(u32)->u32:io=square', 'f:fn(u32)->u32=output',
            'f:fn(u32)->u32:io,io=output', 'f:fn(State)->u32=read',
            'f:fn(borrow State,u32)->u32=inc', 'f=inc;var s=State(0);x=f(s,1)',
            'f=inc;var s=State(0);x=f(borrow mut s,s.n)',
            'f=square;x=f()', 'f=square;x=f(true)', 'x=u64(square)',
            'f=square;x=f==f', 'f=square;g=move f;x=f(3)',
            'f=output;x=f(1)', 'f=id', 'f=move square',
            'f:fn()->View<u8>=square', 'f=1;x=f()',
        ]:
            with self.subTest(body=body), self.assertRaises(CompileError):
                compile_source(SQUARE + STATE + '''fn output(x:u32)->u32:io {return x}
fn id<T:copyable>(x:T)->T {return x}
fn main()->u32 {''' + body + ';return 0}')

    def test_module_call_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'math.liza').write_text('pub struct Box {pub f:fn(u32)->u32}\npub '+SQUARE)
            entry = root / 'main.liza'
            entry.write_text("""import math
fn direct(x:u32)->u32 {return x}
fn main()->u32 {
    direct=math.square
    box=math.Box(direct)
    limits=JsonLimits(128,8,32)
    return direct(1)+box.f(2)+math.square(3)
}""")
            main = next(f for f in lower(load_program(entry)) if f.name == 'main')
            ops = [op for block in main.blocks for op in block.operations]
            self.assertEqual([o.callee for o in ops if o.op == 'call'], ['main.direct', 'math.square'])
            self.assertEqual([o.type for o in ops if o.op == 'struct.construct'], ['math.Box', 'JsonLimits'])
            self.assertEqual(sum(o.op == 'call.indirect' for o in ops), 1)

    def test_unresolved_call_requires_a_visible_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry = Path(tmp) / 'main.liza'
            for body in ['return missing.call(1)', 'f=f(1);return 0',
                         'if true {f=square};return f(1)']:
                with self.subTest(body=body), self.assertRaisesRegex(CompileError, 'unknown or unimported'):
                    entry.write_text(SQUARE + 'fn main()->u32 {' + body + '}')
                    load_program(entry)

    def test_import_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / 'main.liza'
            entry.write_text('import math\nfn main()->u32 {f=math.square;return f(5)}')
            lib = root / 'math.liza'
            lib.write_text(SQUARE)
            with self.assertRaisesRegex(CompileError, 'private'):
                lower(load_program(entry))
            lib.write_text('pub '+SQUARE)
            self.assertIn('@liza_math.square', llvm(lower(load_program(entry))))

    def test_worker_audit_and_storage_origin(self):
        with self.assertRaisesRegex(CompileError, 'worker cannot call unaudited external'):
            compile_source("""fn nested()->u32:io {x=workers.run(1);return 0}
fn worker(id:u32)->u32:io {f=nested;return f()}
fn main()->u32:io {x=workers.run(1);return 0}""")
        with self.assertRaisesRegex(CompileError, 'static storage origin'):
            compile_source("""fn wrap(f:fn(memory.Region)->memory.Region,r:memory.Region)->memory.Region {
    return f(move r)
}
fn main()->u32 {return 0}""")

    def test_linear_arguments(self):
        source = '''fn use(f:fn(File)->u32,x:File)->u32 {return f(move x)}
fn main()->u32 {return 0}'''
        compile_source(source)
        with self.assertRaisesRegex(CompileError, 'explicit move'):
            compile_source(source.replace('move x', 'x'))


@unittest.skipUnless(shutil.which('clang'), 'requires clang')
class Native(unittest.TestCase):
    def run_native(self, module, expected, inspect=False):
        code = llvm(module)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'program.ll'
            src.write_text(code)
            exe = src.with_suffix('.exe')
            for level in ['-O0', '-O2']:
                cmd = ['clang', '-Wno-override-module', level, str(src)]
                subprocess.run(cmd + ['-o', str(exe)], check=True)
                self.assertEqual(subprocess.run([str(exe)]).returncode, expected)
                if inspect:
                    asm = subprocess.check_output(cmd + ['-S', '-o', '-'], text=True)
                    self.assertNotRegex(asm, r'malloc|calloc|liza_rt_|memcpy|memmove')
                    self.assertRegex(asm, r'\b(?:(?:call|jmp)q?\s+\*|(?:blr|br)\s+x\d+)')

    def test_opaque_target(self):
        self.run_native(lower(load_program(EXAMPLE)), 0, inspect=True)

    def test_explicit_context_and_borrows(self):
        self.run_native(compile_source(STATE + '''fn main()->u32 {
            var s=State(3)
            f:fn(borrow mut State,u32)->u32=inc
            g:fn(borrow State)->u32=read
            x=f(borrow mut s,4)
            return g(s)+x
        }'''), 14)

    def test_self_referential_handler(self):
        self.run_native(compile_source("""struct State {f:fn(borrow mut State)->u32;n:u32}
fn inc(borrow mut s:State)->u32 {s.n=s.n+1;return s.n}
fn main()->u32 {var s=State(inc,7);return s.f(borrow mut s)}"""), 8)

    def test_nested_and_large(self):
        self.run_native(compile_source(SQUARE + '''fn get()->fn(u32)->u32 {return square}
fn same(a:[u32;80])->[u32;80] {return a}
fn main()->u32 {
    fs=[get, get]
    g=copy same
    return g([fs[0]()(6);80])[79]
}'''), 36)
