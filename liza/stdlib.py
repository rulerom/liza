"""Trusted library signatures and source; no source-level arbitrary externs."""
from pathlib import Path
from dataclasses import fields, is_dataclass
from .frontend import Parser, Function, Token, Program, Expr


def attach(program):
    libraries = [name for name in ('console', 'file', 'utf8', 'utf8_stream', 'cli', 'net', 'framing', 'json') if getattr(program, 'uses_'+name, False)]
    if getattr(program,'uses_process',False):
        libraries.extend(n for n in ('utf8','process') if n not in libraries)
    if getattr(program,'uses_hmac',False): libraries.append('crypto')
    if getattr(program,'uses_tls',False):
        if 'net' not in libraries: libraries.append('net')
        libraries.append('tls')
    if 'json' in libraries and 'utf8_stream' not in libraries:
        libraries.insert(0,'utf8_stream')
    if 'json' in libraries: libraries.append('json_mut')
    if getattr(program,'uses_json_access',False):
        if 'utf8' not in libraries: libraries.append('utf8')
        libraries.extend(['json_reader','json_writer'])
    uses_workers = getattr(program, 'uses_workers', False)
    uses_channels = getattr(program, 'uses_channels', False)
    uses_group = getattr(program, 'uses_groups', False)
    if uses_group:
        if 'net' not in libraries: libraries.append('net')
        libraries.append('groups')
    if uses_channels: libraries.append('channels')
    if not libraries and not uses_workers and not uses_channels:
        return program, []
    library = Parser('\n'.join((Path(__file__).parent/'stdlib'/ (name+'.liza')).read_text(encoding='utf-8')
                               for name in libraries), internal=True).parse()
    for structure in library.structs:
        if structure.name.text == 'ProcessCommand':
            structure.module = '__liza_process'
        if structure.name.text in ('JsonState','JsonDocument','JsonWriter'):
            structure.module = '__liza_json'
        if structure.name.text == 'Utf8StreamState':
            structure.module = '__liza_utf8_stream'
        if structure.name.text == 'FrameState':
            structure.module = '__liza_framing'
    for fn in library:
        if fn.name.text.startswith(('process.', '__liza_process_')):
            fn.module = '__liza_process'
        if fn.name.text.startswith(('json.', '__liza_json_')):
            fn.module = '__liza_json'
        if fn.name.text.startswith('framing.'):
            fn.module = '__liza_framing'
        if fn.name.text.startswith(('utf8_stream.', '__liza_stream_')):
            fn.module = '__liza_utf8_stream'
        if (fn.name.text.startswith('net.reactor_') and fn.name.text not in ('net.reactor_create','net.reactor_create_at','net.reactor_udp_create','net.reactor_close')) or (fn.name.text.startswith('tls.') and fn.name.text not in ('tls.create','tls.create_with_ca','tls.server','tls.destroy','tls.managed_bytes')) or (fn.name.text.startswith('process.') and fn.name.text in ('process.try_wait','process.wait','process.terminate','process.kill')) or fn.name.text in ('net.accept','net.local_port','net.write','net.udp_port','net.udp_send','file.read_chunk', 'file.write_chunk', 'file.flush'):
            fn.borrowed_params = [0]
    combined = Program()
    combined.module_names = getattr(program,"module_names",[])
    combined.uses_workers = uses_workers
    combined.uses_channels = uses_channels
    combined.uses_groups = uses_group
    combined.declarations = getattr(program,"declarations",[])
    combined.extend(program)
    def calls(node):
        if isinstance(node, Expr) and node.kind == 'call':
            yield node.token.text
        if isinstance(node, list):
            for item in node:
                yield from calls(item)
        elif is_dataclass(node):
            for f in fields(node):
                yield from calls(getattr(node, f.name))
    definitions = {fn.name.text: fn for fn in library}
    needed = set(calls(list(program)))
    pending = list(needed)
    while pending:
        name = pending.pop()
        if name in definitions:
            for callee in calls(definitions[name].body):
                if callee not in needed:
                    needed.add(callee)
                    pending.append(callee)
    combined.extend(fn for fn in library if fn.name.text in needed)
    combined.structs = program.structs + library.structs
    combined.enums = program.enums + library.enums
    externals = [Function(Token(name,1,1), [(Token('value',1,1),t)], [], 'u64', 'io')
                 for name,t in [('__liza_write_text','Text'), ('__liza_write_bytes','View<u8>'),
                                ('__liza_print_u64','u64'), ('__liza_print_i64','i64')]]
    externals.extend(Function(Token(name,1,1), [(Token('value',1,1),t)], [], 'u64', 'io')
                     for name,t in [('__liza_err_text','Text'),('__liza_err_bytes','View<u8>'),
                                    ('__liza_err_print_u64','u64'),('__liza_err_print_i64','i64')])
    externals.append(Function(Token('__liza_read_file',1,1), [(Token('path',1,1),'Text')], [], '__liza_FileRead', 'io'))
    externals.extend([Function(Token('__liza_channels_run',1,1), [(Token('capacity',1,1),'u32'),(Token('budget',1,1),'u64')], [], '__liza_ChannelRaw', 'io,alloc'),
                      Function(Token('channels.send',1,1), [(Token('value',1,1),'u32')], [], 'u32', 'io'),
                      Function(Token('channels.receive',1,1), [], [], 'u64', 'io')])
    externals.append(Function(Token('workers.run',1,1), [(Token('count',1,1),'u32')], [], 'u64', 'io'))
    externals.extend([
        Function(Token('__liza_file_open',1,1), [(Token('path',1,1),'Text')], [], '__liza_FileOpen', 'io'),
        Function(Token('__liza_file_close',1,1), [(Token('handle',1,1),'File')], [], 'u32', 'io'),
        Function(Token('__liza_read_chunk',1,1), [(Token('handle',1,1),'File')], [], '__liza_FileRead', 'io', borrowed_params=[0]),
    ])
    externals.extend([
        Function(Token('__liza_cli_ascii_at',1,1), [(Token('arg',1,1),'Arg'),(Token('index',1,1),'u32')], [], 'u32', 'pure'),
        Function(Token('__liza_cli_count',1,1), [], [], 'u32', 'io'),
        Function(Token('__liza_cli_arg',1,1), [(Token('index',1,1),'u32')], [], 'Arg', 'io'),
        Function(Token('__liza_cli_path',1,1), [(Token('index',1,1),'u32')], [], 'Path', 'io'),
        Function(Token('__liza_cli_equals',1,1), [(Token('arg',1,1),'Arg'),(Token('text',1,1),'Text')], [], 'bool', 'pure'),
        Function(Token('__liza_file_create_path',1,1), [(Token('path',1,1),'Path')], [], '__liza_FileOpen', 'io'),
        Function(Token('__liza_file_write',1,1), [(Token('handle',1,1),'File'),(Token('data',1,1),'View<u8>')], [], 'u64', 'io', borrowed_params=[0]),
        Function(Token('__liza_file_flush',1,1), [(Token('handle',1,1),'File')], [], 'u32', 'io', borrowed_params=[0]),
        Function(Token('__liza_file_open_path',1,1), [(Token('path',1,1),'Path')], [], '__liza_FileOpen', 'io'),
    ])
    externals.append(Function(Token('__liza_crypto_hmac_sha256',1,1),[(Token('key',1,1),'View<u8>'),(Token('data',1,1),'View<u8>')],[],'__liza_Hmac','io,alloc'))
    from .types import product_type
    net_externals = [
        ('__liza_net_random',[],'u64',[]),
        ('__liza_net_udp_bind',['u32','u16'],'__liza_NetDatagram',[]),
        ('__liza_net_udp_port',['net.DatagramSocket'],'u64',[0]),
        ('__liza_net_udp_close',['net.DatagramSocket'],'u32',[]),
        ('__liza_net_udp_send',['net.DatagramSocket','View<u8>','u32','u32','u32','u16'],'u64',[0]),
        ('net.udp_receive',['net.DatagramSocket','memory.Buffer<u8>'],product_type('memory.Buffer<u8>','Result<u64,UdpError>'),[0]),
        ('__liza_net_listen',['u16'],'__liza_NetListener',[]),
        ('__liza_net_accept',['net.Listener'],'__liza_NetStream',[0]),
        ('__liza_net_port',['net.Listener'],'u64',[0]),
        ('__liza_net_close_listener',['net.Listener'],'u32',[]),
        ('__liza_net_close_stream',['net.Stream'],'u32',[]),
        ('__liza_net_write',['net.Stream','View<u8>','u32','u32'],'u64',[0]),
        ('net.read',['net.Stream','memory.Buffer<u8>'],product_type('memory.Buffer<u8>','Result<u32,NetError>'),[0]),
    ]
    reactor_externals = [
        ('__liza_reactor_udp_create',['u32','u16','u32'],'__liza_Reactor',[], 'io,alloc'),
        ('__liza_reactor_udp_port',['net.Reactor'],'u64',[0], 'io'),
        ('__liza_reactor_udp_replace_connected',['net.Reactor','u32','u16'],'u64',[0], 'io'),
        ('__liza_reactor_udp_close_endpoint',['net.Reactor'],'u64',[0], 'io'),
        ('__liza_reactor_udp_send',['net.Reactor','View<u8>','u32','u32','u32','u16'],'u64',[0], 'io'),
        ('net.reactor_udp_receive',['net.Reactor','memory.Buffer<u8>'],product_type('memory.Buffer<u8>','Result<u64,UdpError>'),[0], 'io'),
        ('__liza_reactor_clock',[],'__liza_Clock',[], 'io'),
        ('__liza_reactor_connect_at',['net.Reactor','u32','u16'],'__liza_Connection',[0], 'io'),
        ('__liza_reactor_create_at',['u32','u16','u32'],'__liza_Reactor',[], 'io,alloc'),
        ('__liza_reactor_connect',['net.Reactor','u16'],'__liza_Connection',[0], 'io'),
        ('__liza_reactor_finish_connect',['net.Reactor','net.Connection'],'u64',[0], 'io'),
        ('__liza_reactor_shutdown_write',['net.Reactor','net.Connection'],'u64',[0], 'io'),
        ('__liza_reactor_create',['u16','u32'],'__liza_Reactor',[], 'io,alloc'),
        ('__liza_reactor_accept',['net.Reactor'],'__liza_Connection',[0], 'io'),
        ('__liza_reactor_port',['net.Reactor'],'u64',[0], 'io'),
        ('__liza_reactor_watch_shutdown',['net.Reactor'],'u64',[0], 'io'),
        ('__liza_reactor_shutdown_requested',['net.Reactor'],'u64',[0], 'io'),
        ('__liza_reactor_stop_accepting',['net.Reactor'],'u64',[0], 'io'),
        ('__liza_reactor_poll',['net.Reactor','u32'],'u64',[0], 'io'),
        ('__liza_reactor_interest',['net.Reactor','net.Connection','u32'],'u64',[0], 'io'),
        ('__liza_reactor_ready',['net.Reactor','net.Connection'],'u64',[0], 'io'),
        ('__liza_reactor_disconnect',['net.Reactor','net.Connection'],'u64',[0], 'io'),
        ('__liza_reactor_close',['net.Reactor'],'u32',[], 'io,alloc'),
        ('__liza_reactor_write',['net.Reactor','net.Connection','View<u8>','u32','u32'],'u64',[0], 'io'),
        ('net.reactor_read',['net.Reactor','net.Connection','memory.Buffer<u8>','u32','u32'],
         product_type('memory.Buffer<u8>','Result<u32,ReactorError>'),[0], 'io'),
        ('net.connection_slot',['net.Connection'],'u32',[], 'pure'),
    ]
    group_externals = [
        ('__liza_group_run',['u64']*5+['u32']*4,'__liza_GroupRaw',[], 'io,alloc'),
        ('__liza_group_run_pair',(['u64']*5+['u32']*4)*2,'__liza_GroupPairRaw',[], 'io,alloc'),
        ('__liza_group_send',['u32'],'u32',[], 'io'),
        ('__liza_group_listen',['u16'],'u32',[], 'io,alloc'),
        ('__liza_group_next',[],'u64',[], 'io'),
        ('__liza_group_udp_bind',['u32','u16'],'u32',[], 'io,alloc'),
        ('__liza_group_udp_port',[],'u64',[], 'io'),
        ('__liza_group_udp_send',['View<u8>','u32','u32','u32','u16'],'u64',[], 'io'),
        ('groups.udp_receive',['memory.Buffer<u8>'],product_type('memory.Buffer<u8>','Result<u64,UdpError>'),[], 'io'),
        ('groups.stop',[],'u32',[], 'io'),
        ('groups.stopping',[],'u32',[], 'io'),
        ('groups.busy',[],'u32',[], 'io'),
    ]
    group_network = {'accept','connect','port','finish_connect','interest','ready','disconnect','stop_accepting','write'}
    for n,params,result,borrowed,effect in reactor_externals:
        if n.removeprefix('__liza_reactor_') in group_network:
            group_externals.append((n.replace('__liza_reactor_','__liza_group_'),params[1:],result,[],effect))
        if n == 'net.reactor_read':
            group_externals.append(('groups.read',params[1:],result,[],effect))
    tls_externals = [
        ('__liza_tls_create',['View<u8>','View<u8>','u32','u64','u64','u64'],'__liza_TlsCreate',[], 'io,alloc'),
        ('__liza_tls_step',['u32','tls.Session','View<u8>','u32','u32','u64'],'__liza_TlsRaw',[1], 'io'),
        ('__liza_tls_read',['tls.Session','memory.Buffer<u8>','u32','u32','u64'],product_type('memory.Buffer<u8>','__liza_TlsRaw'),[0], 'io'),
        ('__liza_tls_drain',['tls.Session','memory.Buffer<u8>','u32','u32','u64'],product_type('memory.Buffer<u8>','__liza_TlsRaw'),[0], 'io'),
        ('__liza_tls_destroy',['tls.Session'],'u32',[], 'io,alloc'),
        ('tls.managed_bytes',[],'u64',[], 'pure'),
    ]
    reactor_externals += [
        ('__liza_process_spawn',['Path','bool','View<u8>','View<u8>'],'__liza_ProcessChild',[], 'io,alloc'),
        ('__liza_process_poll',['process.Child','bool'],'__liza_ProcessPoll',[0], 'io'),
        ('__liza_process_op',['process.Child','u32'],'u32',[0], 'io'),
        ('__liza_process_close',['process.Child'],'u32',[], 'io,alloc'),
        ('__liza_fs_stat',['Path'],'__liza_FileInfo',[], 'io'),
        ('__liza_fs_op',['Path','u32'],'u32',[], 'io'),
        ('__liza_fs_utf8_stat',['View<u8>'],'__liza_FileInfo',[], 'io'),
        ('__liza_fs_utf8_op',['View<u8>','u32'],'u32',[], 'io'),
        ('__liza_fs_utf8_file',['View<u8>','bool'],'__liza_FileOpen',[], 'io'),
    ]
    reactor_externals += tls_externals
    reactor_externals += group_externals
    externals.extend(Function(Token(n,1,1),[(Token('p'+str(i),1,1),t) for i,t in enumerate(params)],[],result,effect,borrowed_params=borrowed)
                     for n,params,result,borrowed,effect in reactor_externals)
    externals.extend(Function(Token(n,1,1),[(Token('p'+str(i),1,1),t) for i,t in enumerate(params)],[],result,'io',borrowed_params=borrowed)
                     for n,params,result,borrowed in net_externals)
    return combined, [fn for fn in externals if fn.name.text in needed]


def link_flags(module):
    memory_used = any(op.op.startswith(('region.','buffer.','vec.')) for fn in module for block in fn.blocks for op in block.operations)
    memory_files = [str(Path(__file__).parent/'runtime'/'memory.c')] if memory_used else []
    if not getattr(module,'externals',[]):
        return memory_files
    import sys
    suffix = 'windows' if sys.platform == 'win32' else 'posix'
    names = {fn.name.text for fn in module.externals}
    file_names = {'__liza_read_file','__liza_file_open','__liza_file_close','__liza_read_chunk','__liza_file_open_path','__liza_file_create_path','__liza_file_write','__liza_file_flush'}
    reactor_names = {n for n in names if n.startswith('__liza_reactor_') or n in ('net.reactor_read','net.connection_slot')}
    net_names = reactor_names | {n for n in names if n.startswith('__liza_net_') or n in ('net.read','net.udp_receive')}
    worker_names = {'workers.run'} & names
    channel_names = {n for n in names if n.startswith('channels.') or n == '__liza_channels_run'}
    group_names = {n for n in names if n.startswith(('groups.', '__liza_group_'))}
    cli_names = {n for n in names if n.startswith('__liza_cli_')}
    tls_names = {n for n in names if n.startswith('__liza_tls_') or n=='tls.managed_bytes'}
    crypto_names = {n for n in names if n.startswith('__liza_crypto_')}
    process_names = {n for n in names if n.startswith('__liza_process_')}
    fs_names = {n for n in names if n.startswith('__liza_fs_')}
    libraries = (['console'] if names-file_names-cli_names-net_names-worker_names-channel_names-group_names-tls_names-process_names-fs_names-crypto_names else []) + (['file'] if names & file_names else [])
    if process_names: libraries.append('process')
    if fs_names:
        libraries.append('fs')
        if 'file' not in libraries: libraries.append('file')
    if worker_names: libraries.append('workers')
    if channel_names: libraries.append('channels')
    if group_names: libraries.append('sg3')
    if '__liza_net_random' in names: libraries.append('random')
    if net_names or group_names: libraries.append('net')
    if reactor_names or group_names: libraries.append('reactor')
    if cli_names or process_names or fs_names or names & {'__liza_file_open_path','__liza_file_create_path'}: libraries.append('cli')
    files = memory_files + [str(Path(__file__).parent/'runtime'/ (name+'_'+suffix+'.c')) for name in libraries]
    if channel_names or group_names: files.append(str(Path(__file__).parent/'runtime'/'scoped_channel_core.c'))
    tls_flags = []
    if tls_names or crypto_names:
        from .tls_backend import link_flags as tls_link_flags
        tls_flags = tls_link_flags()
        if tls_names: files += [str(Path(__file__).parent/'runtime'/name) for name in ('tls_openssl.c','tls_binding.c')]
        if crypto_names: files.append(str(Path(__file__).parent/'runtime'/'crypto_openssl.c'))
    if sys.platform == 'win32':
        return files + tls_flags + (['-lws2_32'] if net_names or group_names else []) + (['-lbcrypt'] if '__liza_net_random' in names else [])
    if sys.platform not in ('darwin','linux'):
        raise ValueError('console runtime currently supports Linux, macOS and Windows only')
    return files + tls_flags + ['-pthread']
