"""Guard native GitHub path routing and cancellation policy; no custom CI selector.

Uses independent representative change sets, including transitive dependencies.
YAML BaseLoader preserves the GitHub Actions 'on' key (YAML 1.1 treats it as bool).
Only the positive *, **, ? glob subset used by this repository is supported here.
"""
from copy import deepcopy
from pathlib import Path
import re
import json
import yaml

ROOT = Path(__file__).resolve().parents[1]


def matches(path, pattern):
    assert not any(c in pattern for c in '![]+'), ('unsupported pattern', pattern)
    parts = re.split(r'(\*\*|\*|\?)', pattern)
    expression = ''.join({'**': '.*', '*': '[^/]*', '?': '[^/]'}.get(p, re.escape(p)) for p in parts)
    return re.fullmatch(expression, path) is not None


def selected(workflows, paths, event='pull_request', branch='feature/example'):
    result = set()
    for name, workflow in workflows.items():
        trigger = workflow['on'].get(event)
        if event not in workflow['on']:
            continue
        if event == 'workflow_dispatch':
            result.add(name)
            continue
        if event == 'push' and branch not in trigger['branches']:
            continue
        if any(matches(path, pattern) for path in paths for pattern in trigger['paths']):
            result.add(name)
    return result


# These expectations are independent of the actual YAML filter lists.
COMPILER = {'lui', 'test', 'verified', 'verified-v3', 'verified-v4', 'verified-pipeline',
            'verified-relay-r1', 'verified-relay-r2b', 'verified-relay-r2c',
            'aggregate-lowering', 'mutable-borrow', 'sg3-api', 'sg4-workload', 'http-ws', 'tls-transport', 'json-access', 'process-child'}
CASES = [
    (['demos/lui/counter.liza'], {'lui'}),
    (['tests/test_lui.py'], {'test', 'lui'}),
    (['.github/workflows/lui.yml'], {'ci-policy', 'lui'}),
    (['examples/rtpservice/client.liza', 'examples/apps/liza_rtsp_service.liza'], {'test', 'docs', 'editor', 'tls-transport'}),
    (['tests/test_rtp_service.py', 'tests/native/reactor_connected_udp.c', 'tests/fixtures/rtp_service_examples.json'], {'test', 'editor', 'tls-transport'}),
    (['packaging/macos/rtsp/service.c', 'packaging/macos/rtsp/control.py'], {'rtsp-service'}),
    (['tests/test_rtsp_service.py'], {'test', 'tls-transport', 'rtsp-service'}),
    (['.github/workflows/rtsp-service.yml'], {'ci-policy', 'rtsp-service'}),
    (['tests/test_byte_literals.py'], {'test'}),
    (['tools/monitor_rtsp_endurance.py'], {'test'}),
    (['tests/test_endurance_monitor.py'], {'test'}),
    (['tests/test_rtsp_client.py', 'tests/test_rtsp_protocol.py'], {'test', 'tls-transport'}),
    (['examples/rtsp/client.liza', 'examples/vg/control.liza', 'examples/apps/liza_rtsp.liza'], {'test', 'docs', 'editor', 'tls-transport'}),
    (['tests/test_recorder_agent.py'], {'test', 'tls-transport'}),
    (['tests/native/recorder_fixture.c'], {'test', 'tls-transport'}),
    (['examples/recorder/upload.liza', 'examples/apps/liza_recorder.liza'], {'test', 'docs', 'editor', 'tls-transport'}),
    (['tests/test_process.py', 'tests/native/process_child.c', 'tests/native/process_ownership.c'], {'test', 'process-child'}),
    (['examples/apps/process_child.liza'], {'test', 'docs', 'editor', 'process-child'}),
    (['tests/test_can_codec.py', 'tests/test_can_worker.py'], {'test', 'tls-transport'}),
    (['examples/can/*.liza', 'examples/apps/liza_can.liza'], {'test', 'editor', 'docs', 'tls-transport'}),
    (['tests/test_json_access.py'], {'test', 'json-access'}),
    (['tests/fixtures/can_examples.json'], {'test', 'editor', 'json-access'}),
    (['tests/fixtures/json_access.liza'], {'test', 'editor', 'json-access'}),
    (['examples/json_access.liza'], {'test', 'editor', 'docs', 'json-access'}),
    (['benchmarks/sg4-fanout/adapter.c'], {'sg4-workload'}),
    (['benchmarks/sg4-dual/adapter.c'], {'sg4-workload'}),
    (['examples/apps/rtp/packet.liza'], {'test', 'docs', 'editor', 'sg4-workload', 'tls-transport'}),
    (['docs/basics.md'], {'docs'}),
    (['experiments/scoped_channel/channel.c'], {'scoped-channel-probe'}),
    (['experiments/reactor_wakeup/probe.c'], {'reactor-wakeup-probe', 'notification-refinement', 'sg0-probe', 'sg1-probe', 'reactor-sources', 'sg2-runtime'}),
    (['experiments/sg0/probe.c'], {'sg0-probe'}),
    (['experiments/sg0/status.h'], {'sg0-probe', 'sg1-probe'}),
    (['experiments/sg1/probe.c'], {'sg1-probe'}),
    (['experiments/notification_refinement/probe.c'], {'notification-refinement'}),
    (['experiments/notification_protocol/probe.c'], {'notification-refinement'}),
    (['verification/notification_runtime/check.py'], {'notification-refinement', 'verified-pipeline'}),
    (['experiments/channel_wait/wait.c'], {'channel-wait-probe'}),
    (['verification/scoped_channel/model.py'], {'scoped-channel-model', 'verified-pipeline'}),
    (['verification/notification_protocol/model.py'], {'notification-protocol', 'verified-pipeline'}),
    (['liza/runtime/scoped_channel_core.c'], COMPILER | {'scoped-channel-model', 'reactor-wakeup-probe', 'notification-protocol', 'notification-refinement', 'sg0-probe', 'sg1-probe', 'reactor-sources', 'sg2-runtime'}),
    (['README.md'], set()),
    (['docs/assets/images/liza-logo.png', 'mkdocs.yml'], {'docs'}),
    (['tools/check_docs.py', 'requirements-docs.txt'], {'docs'}),
    (['editors/zed-liza/extension.toml'], {'editor'}),
    (['tests/fixtures/borrow.liza'], {'test', 'editor'}),
    (['tests/test_proxy_lifecycle.py'], {'test'}),
    (['tests/test_sg2.py'], {'test', 'sg2-runtime'}),
    (['tests/test_sg3.py'], {'test', 'sg3-api'}),
    (['tests/test_sg4_groups.py'], {'test', 'sg3-api'}),
    (['tests/native/sg4_groups.c'], {'test', 'sg3-api'}),
    (['examples/workers/udp_groups.liza'], {'test', 'docs', 'editor', 'sg3-api'}),
    (['tests/test_sg4_udp.py'], {'test', 'sg3-api'}),
    (['tests/fixtures/sg4_udp.c'], {'test', 'editor', 'sg3-api'}),
    (['examples/workers/udp_group.liza'], {'test', 'docs', 'editor', 'sg3-api'}),
    (['tests/fixtures/sg3_faults.c'], {'test', 'editor', 'sg3-api'}),
    (['examples/workers/reactor_group.liza'], {'test', 'docs', 'editor', 'sg3-api'}),
    (['tests/native/sg2_runner.c'], {'test', 'sg2-runtime'}),
    (['liza/runtime/sg2_common.h'], COMPILER | {'reactor-sources', 'sg2-runtime'}),
    (['tests/test_reactor_sources.py'], {'test', 'reactor-sources'}),
    (['tests/native/reactor_sources.c'], {'test', 'reactor-sources'}),
    (['examples/apps/liza_proxy_ops.liza'], {'test', 'editor', 'docs'}),
    (['examples/apps/proxy/config.liza'], {'test', 'editor', 'docs', 'http-ws', 'tls-transport'}),
    (['tests/test_httpws.py'], {'test', 'http-ws', 'tls-transport', 'process-child'}),
    (['tests/test_tls.py'], {'test', 'tls-transport'}),
    (['examples/apps/liza_https.liza', 'examples/apps/liza_wss.liza'], {'test', 'editor', 'docs', 'tls-transport'}),
    (['tests/test_tls_transport.py'], {'test', 'tls-transport'}),
    (['tests/fixtures/tls_backpressure.h'], {'test', 'editor', 'tls-transport'}),
    (['tests/native/tls_transport.c'], {'test', 'tls-transport'}),
    (['examples/httpws/http.liza'], {'test', 'editor', 'docs', 'http-ws', 'tls-transport'}),
    (['examples/liza_ws.liza'], {'test', 'editor', 'docs', 'http-ws'}),
    (['examples/apps/liza_proxy.liza'], {'test', 'editor', 'docs', 'verified-relay-r2b', 'verified-relay-r2c'}),
    (['examples/apps/relay/direction.liza'], {'test', 'editor', 'docs', 'verified-relay-r1', 'verified-relay-r2b', 'verified-relay-r2c'}),
    (['liza/backend.py'], COMPILER),
    (['liza/runtime/reactor_common.h'], COMPILER | {'reactor-sources', 'sg2-runtime'}),
    (['liza/stdlib/net.liza'], COMPILER),
    (['verification/relay_r2a/model.py'], {'verified-relay-r2a', 'verified-pipeline'}),
    (['verification/relay_model/model.py'], {'relay-model', 'verified-pipeline'}),
    (['verification/relay_r1/semantic.py'], {'verified-relay-r1', 'verified-relay-r2b', 'verified-relay-r2c', 'verified-pipeline'}),
    (['verification/relay_r2b/semantic.py'], {'verified-relay-r2b', 'verified-relay-r2c', 'verified-pipeline'}),
    (['verification/relay_r2c/check.py'], {'verified-relay-r2c', 'verified-pipeline'}),
    (['verification/v1/memory.py'], {'verified', 'verified-v3', 'verified-pipeline'}),
    (['verification/v2/check.py'], {'verified', 'verified-v3', 'verified-pipeline'}),
    (['verification/v3/toolchain-lock.json'], {'verified-v3', 'verified-pipeline'}),
    (['verification/v4/model.py'], {'verified-v4', 'verified-pipeline'}),
    (['verification/pipeline/runner.py'], {'verified-pipeline'}),
    (['benchmarks/json/corpus.py'], {'json-baseline', 'aggregate-lowering', 'mutable-borrow', 'test'}),
    (['benchmarks/aggregate/run.py'], {'aggregate-lowering', 'mutable-borrow'}),
    (['benchmarks/mutable/emit.py'], {'mutable-borrow', 'test'}),
    (['examples/text/json_mut.liza'], {'test', 'docs', 'editor', 'aggregate-lowering', 'mutable-borrow'}),
    (['tools/check_view_cost.py'], {'test'}),
    (['tools/check_ci.py'], {'ci-policy'}),
    (['docs/basics.md', 'liza/borrowing.py'], COMPILER | {'docs'}),
]


def validate(workflows):
    for name, workflow in workflows.items():
        events = workflow['on']
        assert set(events) == {'push', 'pull_request', 'workflow_dispatch'}, name
        assert events['push']['branches'] == ['main'], name
        assert events['push']['paths'] == events['pull_request']['paths'], name
        assert events['pull_request']['paths'], name
        concurrency = workflow['concurrency']
        assert 'github.workflow' in concurrency['group'], name
        assert 'github.event_name' in concurrency['group'], name
        assert 'github.event.pull_request.number || github.ref' in concurrency['group'], name
        assert concurrency['cancel-in-progress'] == "${{ github.event_name == 'pull_request' }}", name
        own_path = f'.github/workflows/{name}.yml'
        assert selected(workflows, [own_path]) == {name, 'ci-policy'}, own_path
    for paths, expected in CASES:
        actual = selected(workflows, paths)
        assert actual == expected, (paths, sorted(actual), sorted(expected))
        assert selected(workflows, paths, 'push', 'main') == expected, paths
        assert not selected(workflows, paths, 'push'), paths
    assert selected(workflows, ['docs/basics.md'], 'workflow_dispatch') == set(workflows)
    # Frozen baselines are dependencies too, even without a Python import.
    for verifier, manifest in [('verified', 'verification/v1/v0-baseline.json'),
                               ('verified', 'verification/v2/baseline.json'),
                               ('verified-v3', 'verification/v3/baseline.json')]:
        for path in json.loads((ROOT / manifest).read_text()):
            assert verifier in selected(workflows, [path]), (verifier, path)
    # This checks union semantics, not GitHub's server-side diff limits.
    # Broad changes cannot accidentally select only the first matching file.
    assert selected(workflows, ['docs/basics.md'] * 350 + ['liza/ir.py']) == COMPILER | {'docs'}


def change_paths(workflows, name, path, remove=False):
    for event in ('push', 'pull_request'):
        patterns = workflows[name]['on'][event]['paths']
        if remove:
            patterns.remove(path)
        else:
            patterns.append(path)


def main():
    workflows = {p.stem: yaml.load(p.read_text(), Loader=yaml.BaseLoader)
                 for p in sorted((ROOT / '.github/workflows').glob('*.yml'))}
    validate(workflows)
    # Broken routing must be caught, including an understated transitive dependency.
    for mutate in (
        lambda w: w['test']['on']['push'].update(branches=['main', 'feature/example']),
        lambda w: change_paths(w, 'verified', 'docs/**'),
        lambda w: change_paths(w, 'verified-relay-r2c', 'verification/relay_r1/**', remove=True),
        lambda w: w['test']['concurrency'].update({'cancel-in-progress': 'false'}),
    ):
        broken = deepcopy(workflows)
        mutate(broken)
        try:
            validate(broken)
        except AssertionError:
            pass
        else:
            raise AssertionError('CI routing mutation escaped detection')
    print(f'{len(workflows)} workflows: {len(CASES)} change sets, manual dispatch, '
          'branch/cancellation policy and 4 negative controls passed')


if __name__ == '__main__':
    main()
