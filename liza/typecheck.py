"""Infer literal contexts without emitting or reordering executable operations."""
from dataclasses import replace
from .frontend import CompileError, Struct, Function
from .readonly import readonly_root
from .types import display_type, is_function, function_type, function_parts, INTEGER_TYPES, SCALAR_TYPES, bounds, signed, convert_integer, is_array, is_view, element_type, array_type, array_length, validate_type, generic_args


class TypeVariable:
    def __init__(self):
        self.parent = self
        self.type = None

    def root(self):
        if self.parent is not self:
            self.parent = self.parent.root()
        return self.parent


def infer_expression(expr, names, value_types, signatures, expected=None, structs=None, access_module="", readonly_names=frozenset()):
    if structs is None:
        structs = {}
    variants = getattr(structs, "variants", {})
    constructors = []
    generic_calls = []
    memory_calls = []
    invocations = []
    mono = getattr(signatures, "monomorphizer", None)
    variables, integers, signed_operands, literals = {}, [], [], []
    scalars, arrays, projections, derived, empty_elements = [], [], [], [], []

    def bind(var, type_name, token):
        root = var.root()
        if root.type and root.type != type_name:
            raise CompileError(token, f'expected {display_type(type_name)}, got {display_type(root.type)}')
        root.type = type_name

    def unify(left, right, token):
        left, right = left.root(), right.root()
        if left is right:
            return
        if left.type and right.type and left.type != right.type:
            raise CompileError(token, f'expected {left.type}, got {right.type}')
        left.type = left.type or right.type
        right.parent = left

    def visit(node):
        var = TypeVariable()
        variables[id(node)] = var
        token = node.token
        if node.kind == "call" and node.type_args and not token.text.startswith(("memory.", "vec.")) and (mono is None or token.text not in mono.templates):
            raise CompileError(token, "non-generic declaration does not accept type arguments")
        if (node.kind == 'call' and not access_module and token.text.split('.')[0] in names
                and token.text not in signatures and token.text not in structs
                and (mono is None or token.text not in mono.templates)):
            node.as_invocation()
        if node.kind == 'invoke':
            invocations.append((node, var, [visit(a) for a in node.args]))
            derived.append(var)
        elif node.kind == 'bytes':
            bind(var, 'View<u8>', token)
        elif node.kind == 'text':
            bind(var, 'Text', token)
        elif node.kind == 'literal':
            integers.append((var, token))
            literals.append((var, token))
        elif node.kind.startswith('convert.'):
            bind(var, token.text, token)
            arg = node.args[0]
            if arg.kind == 'literal':
                literal_var = TypeVariable()
                literal_var.type = 'integer'
                variables[id(arg)] = literal_var
                try:
                    value = int(arg.token.text, 16 if arg.token.text.lstrip('-').startswith('0x') else 10)
                    convert_integer(value, token.text, node.kind.split('.')[1])
                except ValueError as error:
                    raise CompileError(arg.token, str(error)) from None
            else:
                integers.append((visit(arg), arg.token))
        elif node.kind in ('copy', 'move', 'borrow_mut'):
            unify(var, visit(node.args[0]), token)
            if node.kind == 'move' and node.args[0].kind != 'name':
                raise CompileError(token, 'move requires a local binding')
        elif node.kind == 'bool':
            bind(var, 'bool', token)
        elif node.kind == 'name':
            if token.text in names:
                bind(var, value_types[names[token.text]], token)
            else:
                symbol = token.text
                if access_module and '.' not in symbol:
                    symbol = access_module+'.'+symbol
                if symbol not in getattr(signatures, 'reference_targets', ()):
                    if mono and symbol in mono.templates:
                        raise CompileError(token, 'generic declaration requires specialization')
                    if access_module:
                        raise CompileError(token, f'unknown or unimported declaration {token.text!r}')
                    raise CompileError(token, f'unknown value {token.text!r}')
                fn = signatures[symbol]
                params = [('mutable' if i in fn.mutable_params else
                           'readonly' if i in fn.readonly_params else 'value', t)
                          for i, (_, t) in enumerate(fn.params)]
                node.kind = 'function_ref'
                node.token = replace(token, text=symbol)
                bind(var, function_type(params, fn.result_type, fn.effect_contract), token)
        elif node.kind == 'variant':
            if '.' in token.text:
                type_name, case = token.text.rsplit('.',1)
                bind(var, type_name, token)
            constructors.append((node, var, [visit(arg) for arg in node.args]))
            derived.append(var)
        elif node.kind in ('array', 'array.repeat'):
            element = TypeVariable()
            for arg in node.args:
                unify(element, visit(arg), arg.token)
            count = int(node.type_args[0]) if node.kind == 'array.repeat' else len(node.args)
            arrays.append((var, element, count, token))
            derived.append(var)
            if not node.args:
                empty_elements.append(element)
        elif node.kind in ('index', 'view', 'field'):
            source = visit(node.args[0])
            for arg in node.args[1:]:
                bind(visit(arg), 'u32', arg.token)
            projections.append((node.kind, var, source, token, node))
            derived.append(var)
        elif node.kind == 'call' and token.text.startswith(('memory.', 'vec.')):
            memory_calls.append((node,var,[visit(arg) for arg in node.args]))
            derived.append(var)
        elif node.kind == 'call' and mono and token.text in mono.templates:
            generic_calls.append((node, var, [visit(arg) for arg in node.args]))
            derived.append(var)
        elif node.kind == 'call' and token.text in structs:
            structure = structs[token.text]
            visibility = getattr(structs, "visibility", {}).get(token.text)
            if visibility and visibility[0] != access_module and any(f not in visibility[1] for f,_ in structure.fields):
                raise CompileError(token, "constructor contains private fields: "+token.text)
            if len(node.args) != len(structure.fields):
                raise CompileError(token, f'wrong number of constructor arguments for {token.text!r}')
            for arg, (_, type_name) in zip(node.args, structure.fields):
                bind(visit(arg), type_name, arg.token)
            bind(var, token.text, token)
        elif node.kind == 'call':
            if token.text not in signatures:
                raise CompileError(token, f'unknown function {token.text!r}')
            fn = signatures[token.text]
            if len(node.args) != len(fn.params):
                raise CompileError(token, f'wrong number of arguments for {token.text!r}')
            for arg, (_, type_name) in zip(node.args, fn.params):
                bind(visit(arg), type_name, arg.token)
            bind(var, fn.result_type, token)
        else:
            args = [visit(arg) for arg in node.args]
            if node.kind == 'not' or token.text in ('&&', '||'):
                bind(var, 'bool', token)
                for arg in args:
                    bind(arg, 'bool', token)
            elif token.text in ('==', '!=', '<', '<=', '>', '>='):
                bind(var, 'bool', token)
                unify(args[0], args[1], token)
                if token.text not in ('==', '!='):
                    integers.append((args[0], token))
                else:
                    scalars.append((args[0], token))
            elif token.text in ('<<', '>>'):
                unify(var, args[0], token)
                integers.append((var, token))
                bind(args[1], 'u32', node.args[1].token)
            else:
                integers.append((var, token))
                for arg in args:
                    unify(var, arg, token)
                if node.kind == 'neg':
                    signed_operands.append((var, token))
        return var

    root = visit(expr)
    if expected:
        bind(root, expected, expr.token)
    # Composite constraints propagate context both into literals and out of
    # typed elements. Do not default a composite or an empty element to u32.
    def solve():
        changed = True
        while changed:
            before = tuple(v.root().type for v in list(variables.values()) + [e for _, e, _, _ in arrays])
            for node, result, arguments in list(invocations):
                target = arguments[0].root().type
                if target is None:
                    continue
                if not is_function(target):
                    raise CompileError(node.token, 'expected a function reference')
                params, output, contract = function_parts(target)
                if len(arguments) != 1 + len(params):
                    raise CompileError(node.token, 'wrong number of callback arguments')
                # Keep the callee as value operand zero for evaluation order and
                # all existing call-site ownership and exclusivity checks.
                formals = [('value', target)] + params
                for arg, (_, t) in zip(arguments, formals):
                    bind(arg, t, node.token)
                bind(result, output, node.token)
                node.kind = 'call'
                node.token = replace(node.token, text=target)
                signatures[target] = Function(node.token, [(node.token, t) for _, t in formals],
                    [], output, contract,
                    readonly_params=[i for i,(mode,_) in enumerate(formals) if mode == 'readonly'],
                    mutable_params=[i for i,(mode,_) in enumerate(formals) if mode == 'mutable'])
                invocations.remove((node, result, arguments))
            for node, result, arguments in list(memory_calls):
                from .memory import signature as memory_signature
                from .vectors import signature as vec_signature
                signature = vec_signature if node.token.text.startswith('vec.') else memory_signature
                try:
                    fn = signature(node, [a.root().type for a in arguments], mono)
                except ValueError as error:
                    raise CompileError(node.token, str(error)) from None
                if fn is None: continue
                for argument, (_, t) in zip(arguments, fn.params):
                    bind(argument, t, node.token)
                bind(result, fn.result_type, node.token)
                node.token = fn.name
                node.type_args = []
                memory_calls.remove((node,result,arguments))
            for node, result, arguments in list(generic_calls):
                declaration = mono.templates[node.token.text]
                args = node.type_args or mono.infer_arguments(declaration,
                    [a.root().type for a in arguments], result.root().type, node.token)
                if args is None:
                    continue
                concrete = mono.instantiate(declaration, args, node.token)
                if isinstance(concrete, Struct):
                    structs.ensure(concrete.name.text)
                    visibility = getattr(structs, 'visibility', {}).get(concrete.name.text)
                    if visibility and visibility[0] != access_module and any(t.text not in visibility[1] for t,_ in concrete.fields):
                        raise CompileError(node.token, 'constructor contains private fields')
                    parameters, output = concrete.fields, concrete.name.text
                else:
                    parameters, output = concrete.params, concrete.result_type
                if len(arguments) != len(parameters):
                    raise CompileError(node.token, 'wrong number of arguments')
                for argument, (_, t) in zip(arguments, parameters):
                    bind(argument, t, node.token)
                bind(result, output, node.token)
                node.token = replace(node.token, text=concrete.name.text)
                node.type_args = []
                generic_calls.remove((node, result, arguments))
            for node, result, payloads in constructors:
                case = node.token.text.rsplit('.',1)[-1]
                t = result.root().type
                if t is None and case == 'Some' and len(payloads)==1 and payloads[0].root().type:
                    t = 'Option<'+payloads[0].root().type+'>'
                    bind(result, t, node.token)
                if t is None:
                    continue
                try:
                    validate_type(t, structs, False)
                except ValueError as error:
                    raise CompileError(node.token, str(error)) from None
                if t not in variants or case not in dict(variants[t].cases):
                    raise CompileError(node.token, 'constructor does not belong to expected variant type')
                if '.' not in node.token.text and generic_args(t) is None:
                    raise CompileError(node.token, 'user variant constructors require Type.Alternative')
                payload = dict(variants[t].cases)[case]
                if len(payloads) != (0 if payload is None else 1):
                    raise CompileError(node.token, 'wrong number of variant payload arguments')
                if payload is not None:
                    bind(payloads[0], payload, node.token)
            for aggregate, element, count, token in arrays:
                t = aggregate.root().type
                if t:
                    if not is_array(t) or array_length(t) != count:
                        raise CompileError(token, 'array literal length/type mismatch')
                    bind(element, element_type(t), token)
                if element.root().type:
                    if is_view(element.root().type):
                        raise CompileError(token, 'views cannot be stored in arrays')
                    bind(aggregate, array_type(element.root().type, count), token)
            for kind, result, source, token, node in projections:
                t = source.root().type
                if not t:
                    if kind == 'index' and result.root().type:
                        for aggregate, element, _, _ in arrays:
                            if aggregate.root() is source.root():
                                bind(element, result.root().type, token)
                    continue
                if kind == 'field':
                    if token.text == 'len' and (is_array(t) or is_view(t) or t == 'Text'):
                        bind(result, 'u32', token)
                        continue
                    if t not in structs:
                        raise CompileError(token, 'field access requires a structure value')
                    if not t.startswith('__liza_') and not structs[t].properties['copyable'] and not readonly_root(node.args[0], readonly_names):
                        raise CompileError(token, 'resource structure requires whole-value unpack; field access is not supported')
                    fields = dict(structs[t].fields)
                    if token.text not in fields:
                        raise CompileError(token, f'unknown field {token.text!r} in {t}')
                    visibility = getattr(structs, "visibility", {}).get(t)
                    if visibility and visibility[0] != access_module and token.text not in visibility[1]:
                        raise CompileError(token, f"private field {t}.{token.text}")
                    bind(result, fields[token.text], token)
                else:
                    if not is_array(t) and not is_view(t):
                        raise CompileError(token, 'view requires an array or view binding' if kind == 'view' else 'index requires array or view')
                    target = element_type(t)
                    bind(result, f'View<{target}>' if kind == 'view' else target, token)
            after = tuple(v.root().type for v in list(variables.values()) + [e for _, e, _, _ in arrays])
            changed = before != after
    solve()
    excluded = {v.root() for v in derived + empty_elements}
    for var in variables.values():
        if var.root().type is None and var.root() not in excluded:
            var.root().type = 'u32'
    solve()
    if any(v.root().type is None for v in variables.values()):
        raise CompileError(expr.token, 'cannot infer composite type; provide a type annotation')
    for var, token in integers:
        if var.root().type not in INTEGER_TYPES:
            raise CompileError(token, f'expected integer, got {var.root().type}')
    for var, token in scalars:
        if var.root().type not in SCALAR_TYPES:
            raise CompileError(token, 'equality is only defined for scalar types')
    for var, token in signed_operands:
        if not signed(var.root().type):
            raise CompileError(token, 'negation requires a signed integer')
    for var, token in literals:
        type_name = var.root().type
        try:
            value = int(token.text, 16 if token.text.lstrip('-').startswith('0x') else 10)
        except ValueError:
            raise CompileError(token, f'invalid {type_name} literal') from None
        low, high = bounds(type_name)
        if not low <= value <= high:
            raise CompileError(token, f'literal is outside {type_name} range')
    return {key: var.root().type for key, var in variables.items()}
