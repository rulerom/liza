---
description: "Первая программа на Liza: проверка исходника, нативная сборка, запуск и знакомство с условиями и типами."
---

# Быстрый старт

## Требования

Нужны исходники Liza, Python 3.9+ и Clang в PATH. Сборка выполняется
на целевой системе; готовому бинарнику Python и Clang не нужны.

| Система | Проверенная архитектура | Инструменты |
| --- | --- | --- |
| Linux | x86-64 | Python, Clang и системный toolchain для линковки |
| macOS | ARM64 / Apple Silicon | Python и Xcode Command Line Tools с Clang |
| Windows | x86-64 | Python, Clang, MSVC Build Tools и Windows SDK; x64 Native Tools Command Prompt |

## Получите исходники

```sh
git clone https://github.com/rulerom/liza.git
cd liza
```

Дальше выполняйте команды из корня репозитория.

## Первая программа — Hello World

```liza
fn main() -> u32 : io {
    match console.println("Hello, Liza!") {
        Ok(written) => { return 0 }
        Err(error) => { return 1 }
    }
}
```

Исходник уже есть в `examples/hello.liza`. Linux/macOS:

```sh
python3 -m liza build examples/hello.liza
./build/hello
```

Windows, в **x64 Native Tools Command Prompt**:

```bat
python -m liza build examples/hello.liza
build\hello.exe
```

Программа печатает `Hello, Liza!` и возвращает 0 при успешном выводе.
Отказ вывода обрабатывается через `Result` и возвращает код 1.
[Контракт консоли](io-model.md).

`build` сохраняет исполняемый файл в `build/`. Путь можно задать явно:
`python3 -m liza build examples/hello.liza -o hello` или на Windows
`python -m liza build examples/hello.liza -o hello.exe`.

Для разового запуска используйте `python3 -m liza run examples/hello.liza`
(на Windows — `python` вместо `python3`). `run` создаёт временный бинарник,
запускает его и удаляет после завершения.

## Что попробовать дальше

Изучите [основы языка](basics.md), выберите [готовый пример](reference-programs.md)
или откройте [практикум с командами запуска](practice.md).

## Явный выбор LLVM/Clang

Liza использует выбранный Clang и для определения target/ABI, и для сборки.
Можно выбрать LLVM 23 вместо системного Apple Clang без изменения исходника:

```sh
/opt/homebrew/opt/llvm/bin/clang --version
python3 -m liza build examples/hello.liza --clang /opt/homebrew/opt/llvm/bin/clang
```

Это путь Homebrew на Apple Silicon; проверьте фактическую версию установленного
пакета. Для тестов и benchmark runners, которые ищут `clang` в PATH:

```sh
PATH=/opt/homebrew/opt/llvm/bin:$PATH python3 -m unittest discover -s tests -v
```

Путь не закрепляет версию пакета навсегда. Для воспроизводимых измерений сохраняйте
полный вывод `clang --version` вместе с target, флагами и хешами артефактов.
Системные инструменты линковки и SDK по-прежнему необходимы. Закреплённые toolchains
отдельных экспериментов Verified имеют собственные контракты версий.
