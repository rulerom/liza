"""Verify the installed lexer and rendered example after mkdocs build --strict."""
from html.parser import HTMLParser
from pathlib import Path
import re
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Error, Keyword, Name, Number, Operator, String

ROOT = Path(__file__).resolve().parents[1]


class CodeBlocks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == 'code':
            self.current = {'text': '', 'classes': set()}
        elif tag == 'span' and self.current is not None:
            self.current['classes'].update(dict(attrs).get('class', '').split())

    def handle_data(self, data):
        if self.current is not None:
            self.current['text'] += data

    def handle_endtag(self, tag):
        if tag == 'code' and self.current is not None:
            self.blocks.append(self.current)
            self.current = None


def check_api():
    """Compare documented library declarations with the trusted Liza sources."""
    declarations = {}
    for path in (ROOT / 'liza/stdlib').glob('*.liza'):
        for name, args in re.findall(r'^fn (\w+\.\w+)([^{\n]+)', path.read_text(encoding='utf-8'), re.M):
            declarations[name] = (name + args).strip()

    documented = {}
    for page in (ROOT / 'docs').glob('api-*.md'):
        text = page.read_text(encoding='utf-8')
        for name, signature in re.findall(r'^### (\w+\.\w+)\n\n```liza\n([^\n]+)\n```', text, re.M):
            assert name not in documented, f'Duplicate API entry: {name}'
            documented[name] = signature
    for name, signature in declarations.items():
        assert documented.get(name) == signature, f'Update API entry: {signature}'
    print(f'{len(declarations)} library declarations checked against {len(documented)} API entries.')


def check():
    check_api()
    lexer = get_lexer_by_name('liza')
    assert lexer.name == 'Liza', 'Liza Pygments entry point not installed'
    assert (Keyword, 'mut') in list(lexer.get_tokens('borrow mut value:Holder'))
    assert (Keyword, 'borrow') in list(lexer.get_tokens('borrow value:Holder'))
    assert (String.Double, 'b"') in list(lexer.get_tokens('b"PLAY"'))
    assert (String.Escape, '\\xff') in list(lexer.get_tokens('b"\\xff"'))
    sources = sorted((ROOT/'examples').rglob('*.liza'))
    for source in sources:
        errors = [(t, text) for t, text in lexer.get_tokens(source.read_text(encoding='utf-8')) if t in Error]
        assert not errors, (source, errors)
    sample = 'fn f(x:u32)->u32:alloc { // move 42\n s="fn \\n"\n n=0x80\n return x +% 1 }'
    tokens = list(lexer.get_tokens(sample))
    for expected in [(Keyword, 'fn'), (Name.Function, 'f'), (Keyword.Type, 'u32'),
                     (Keyword, 'alloc'), (Comment.Single, '// move 42'),
                     (String.Double, 'fn '), (String.Escape, '\\n'),
                     (Number.Hex, '0x80'), (Operator, '+%'), (Number.Integer, '1')]:
        assert expected in tokens, expected
    for operator in ('+%', '-%', '*%', '+|', '-|', '*|', '<<', '>>', '=>', '->'):
        assert (Operator, operator) in list(lexer.get_tokens(operator)), operator

    source = (ROOT/'examples/bounded_vec.liza').read_text(encoding='utf-8').strip()
    html = (ROOT/'site/bounded-vec-walkthrough.html').read_text(encoding='utf-8')
    parser = CodeBlocks(); parser.feed(html)
    blocks = [b for b in parser.blocks if b['text'].strip() == source]
    assert len(blocks) == 1, 'Walkthrough must contain the exact executable example once'
    assert {'k', 'kt', 'nf', 'mi', 'c1', 'hll'} <= blocks[0]['classes'], blocks[0]['classes']
    assert 'id="__codelineno-0-28"' in html, 'Expected 28 linked source lines'
    assert '--8&lt;--' not in html, 'Unexpanded source include'
    # Existing pages must gain highlighting too, not only the new walkthrough.
    core = CodeBlocks(); core.feed((ROOT/'site/core.html').read_text(encoding='utf-8'))
    assert any({'k', 'kt', 'mi'} <= b['classes'] for b in core.blocks)
    diagrams = (ROOT/'site/concurrency-architecture.html').read_text(encoding='utf-8')
    assert diagrams.count('class="mermaid"') == 6, 'Concurrency diagrams must render as Mermaid blocks'
    sg1 = (ROOT/'site/sg1-reactor-worker.html').read_text(encoding='utf-8')
    assert sg1.count('class="mermaid"') == 1, 'SG1 architecture must render as a Mermaid block'
    # Every source example on these pages must use the Liza lexer, including
    # partial and deliberately invalid examples. Grammar stays plain text.
    for page in ('core', 'basics', 'connection-table', 'getting-started',
                 'local-subviews', 'numeric-model'):
        markdown = (ROOT/'docs'/(page+'.md')).read_text(encoding='utf-8')
        rendered = CodeBlocks()
        rendered.feed((ROOT/'site'/(page+'.html')).read_text(encoding='utf-8'))
        for language, source in re.findall(r'^```([^\n]*)\n(.*?)^```', markdown, re.M | re.S):
            if language.strip() == 'text':
                assert not re.search(r'^(?:fn |struct |var |import |.*borrow mut)', source, re.M), (page, source)
            if language.strip() == 'liza' and '--8<' not in source:
                matches = [b for b in rendered.blocks if b['text'].strip() == source.strip()]
                assert matches and all(b['classes'] for b in matches), (page, source)

    for page,example in [('utf8','utf8_file'),('utf8-stream','utf8_stream_file')]:
        utf8 = CodeBlocks(); utf8.feed((ROOT/'site'/(page+'.html')).read_text(encoding='utf-8'))
        utf8_source = (ROOT/'examples'/(example+'.liza')).read_text(encoding='utf-8').strip()
        assert sum(b['text'].strip()==utf8_source for b in utf8.blocks)==1, 'UTF-8 example must match its source'
    cli = CodeBlocks(); cli.feed((ROOT/'site/cli.html').read_text(encoding='utf-8'))
    app_source = (ROOT/'examples/apps/liza_text.liza').read_text(encoding='utf-8').strip()
    assert sum(b['text'].strip()==app_source for b in cli.blocks)==1, 'CLI source include mismatch'
    copy = CodeBlocks(); copy.feed((ROOT/'site/file-output.html').read_text(encoding='utf-8'))
    copy_source = (ROOT/'examples/apps/liza_copy.liza').read_text(encoding='utf-8').strip()
    assert sum(b['text'].strip()==copy_source for b in copy.blocks)==1, 'Copy source include mismatch'
    print(f'{len(sources)} examples lexed; token categories, rendered source, numbered lines and existing pages verified.')


if __name__ == '__main__':
    check()
