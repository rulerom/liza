"""Logical scalar types. No target ABI or LLVM representation belongs here."""
INTEGER_TYPES = tuple(f'{sign}{width}' for sign in ('u', 'i') for width in (8, 16, 32, 64))
SCALAR_TYPES = INTEGER_TYPES + ('bool',)


def width(type_name):
    return int(type_name[1:])


def signed(type_name):
    return type_name.startswith('i')


def bounds(type_name):
    bits = width(type_name)
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed(type_name) else (0, (1 << bits) - 1)


def convert_integer(value, target, mode):
    """Mathematical conversion for compile-time integers, independent of LLVM."""
    low, high = bounds(target)
    if mode == 'wrap':
        modulus = 1 << width(target)
        result = value % modulus
        return result - modulus if signed(target) and result > high else result
    if mode == 'saturate':
        return max(low, min(high, value))
    if mode != 'checked':
        raise ValueError(f'unknown conversion mode: {mode}')
    if not low <= value <= high:
        raise ValueError(f'literal is outside {target} range')
    return value


def is_function(t):
    return t.startswith('fn<')


def function_type(params, result, contract):
    """Balanced canonical encoding, including nested callbacks and effect sets."""
    parts = [mode+'<'+t+'>' for mode, t in params]
    parts.extend([result, '!'+('+'.join(sorted(effects(contract))) or 'pure')])
    return 'fn<'+','.join(parts)+'>'


def function_parts(t):
    parts = type_application(t)[1]
    params = [(p.split('<', 1)[0], p[p.index('<')+1:-1]) for p in parts[:-2]]
    return params, parts[-2], parts[-1][1:].replace('+', ',')


def display_type(t):
    if is_function(t):
        params, result, contract = function_parts(t)
        prefixes = {'value': '', 'readonly': 'borrow ', 'mutable': 'borrow mut '}
        args = ','.join(prefixes[m]+display_type(p) for m,p in params)
        output = display_type(result)
        if is_function(result):
            output = '('+output+')'
        return 'fn('+args+')->'+output+('' if contract == 'pure' else ':'+contract)
    if is_array(t):
        return '['+display_type(element_type(t))+';'+t[1:-1].rsplit(';', 1)[1]+']'
    app = type_application(t)
    if app:
        return app[0]+'<'+','.join(map(display_type, app[1]))+'>'
    return t


def map_function(t, transform):
    params, result, contract = function_parts(t)
    return function_type([(m, transform(p)) for m, p in params], transform(result), contract)


def value_properties(type_name):
    """Semantic capabilities, independent of byte size and target layout."""
    if type_name in ('Arg', 'Path'):
        return {'copyable': True, 'implicit_copy': True, 'process_borrow': True}
    if type_name in ('File','net.Listener','net.Stream','net.DatagramSocket','net.Reactor','tls.Session','process.Child'):
        return {'copyable': False, 'implicit_copy': False}
    if not is_function(type_name) and type_name not in SCALAR_TYPES + ('Text','net.Connection'):
        raise ValueError(f'unknown value type: {type_name}')
    return {'copyable': True, 'implicit_copy': True}


def is_array(t):
    return t.startswith('[')


def is_view(t):
    return t.startswith('View<')


def element_type(t):
    return t[1:-1].rsplit(';', 1)[0] if is_array(t) else t[5:-1]


def array_length(t):
    return int(t[1:-1].rsplit(';', 1)[1])


def array_type(element, length):
    return f'[{element};{length}]'


def validate_type(t, structs, allow_view=True):
    if hasattr(structs, "ensure"):
        return structs.ensure(t, allow_view)
    if is_array(t):
        validate_type(element_type(t), structs, False)
    elif is_view(t):
        if not allow_view:
            raise ValueError('views cannot be stored in aggregates or returned')
        validate_type(element_type(t), structs, False)
    elif t not in SCALAR_TYPES and t not in structs:
        raise ValueError(f'unknown type {t!r}')


def generic_args(t):
    if not t.startswith(('Option<', 'Result<')):
        return None
    depth, start, args = 0, t.index('<')+1, []
    for i in range(start, len(t)-1):
        c = t[i]
        if c in '<[': depth += 1
        elif c in '>]': depth -= 1
        elif c == ',' and depth == 0:
            args.append(t[start:i]); start = i+1
    args.append(t[start:-1])
    return args


def type_application(t):
    """Split a named application, including user generics and capacity arguments."""
    if '<' not in t or t.startswith('['): return None
    head, tail = t.split('<',1)
    if not t.endswith('>'): return None
    depth, start, args = 0, 0, []
    for i,c in enumerate(tail[:-1]):
        if c in '<[': depth += 1
        elif c in '>]': depth -= 1
        elif c == ',' and depth == 0:
            args.append(tail[start:i]); start=i+1
    args.append(tail[start:-1])
    return head,args


def is_buffer(t):
    return t.startswith('memory.Buffer<')


def buffer_element(t):
    return t[len('memory.Buffer<'):-1]


def effects(contract):
    return set(contract.split(',')) - {'pure'}


def is_vec(t):
    return t.startswith('vec.Vec<')


def vec_element(t):
    return t[len('vec.Vec<'):-1]


def product_type(a, b):
    return '__liza_Product<'+a+','+b+'>'


def is_product(t):
    return t.startswith('__liza_Product<')


def product_args(t):
    return type_application(t)[1]


def consumed_components(t, structs):
    """Positional whole-value decomposition; never partial field moves."""
    if is_product(t):
        return product_args(t)
    if t in structs and not structs[t].properties['copyable']:
        return tuple(member for _, member in structs[t].fields)
    raise ValueError('unpack requires a linear product or resource structure')
