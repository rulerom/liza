---
social_title: "Liza — системный язык для сетевых сервисов"
description: "Liza — экспериментальный системный язык для сетевой инфраструктуры с определённой семантикой и явным управлением ресурсами."
hide:
  - toc
---

<div class="liza-hero">
  <img class="liza-hero-logo" src="assets/images/liza-logo.png" alt="Логотип Liza" width="640" height="640">
  <p class="liza-eyebrow">LIZA · ЭКСПЕРИМЕНТАЛЬНЫЙ ЯЗЫК</p>
  <h1>Сетевые сервисы.<br>Явные ресурсы. Проверяемые свойства.</h1>
  <p class="liza-definition">Liza — экспериментальный системный язык для сетевой инфраструктуры: прокси, шлюзов и протокольных сервисов. Он сочетает определённую семантику, явное управление ресурсами и инструменты проверки отдельных свойств программ.</p>
  <p class="liza-lead">Нативные программы для Linux, macOS и Windows. Язык и API ещё меняются.</p>
  <div class="liza-actions">
    <a class="liza-button liza-button-primary" href="getting-started.html">Запустить первую программу</a>
    <a class="liza-button" href="basics.html">Изучить язык</a>
    <a class="liza-button" href="https://github.com/rulerom/liza">GitHub</a>
  </div>
</div>

## Hello, Liza!

```liza
--8<-- "examples/hello.liza"
```

Эффект `io` сообщает о вводе или выводе. Функция `console.println` возвращает
`Result`. При успешной записи программа завершается с кодом 0, при ошибке — с кодом 1.

## Четыре принципа

- **Определённая арифметика.** Выберите поведение при переполнении в самой [операции](numeric-model.md).
- **Явное владение.** Владелец [буфера](regions.md) отвечает за его освобождение. Для чтения можно передать [представление данных](readonly-access.md).
- **Всегда иметь план Б.** Опишите, как программа [восстановится после отказа](design.md#plan-b) или завершит работу.
- **Проверяемые свойства.** Для выбранных программ можно проверить отдельные свойства кода и преобразований компилятора. [Что именно проверяется](verification-pipeline.md).

## Приложения на Liza

[Публикатор RTSP](rtp-service-client.md) передаёт видео камеры в конференцию VideoGrace без декодирования H.264.

```mermaid
flowchart LR
    Camera["Камера"] -->|RTSP| Publisher["Публикатор на Liza"]
    CAN["Сервер заданий CAN"] -->|WSS| Publisher
    Publisher -->|RTP| VG["VideoGrace"]
```

- [TCP-прокси](tcp-proxy-operations.md) передаёт данные в обе стороны и ограничивает очереди при медленном чтении.
- [CAN Echo Worker](can-worker.md) принимает и отменяет задания через защищённое соединение.
- [Recorder Agent](recorder-agent.md) запускает процесс записи и публикует результат в хранилище.

[Все примеры](reference-programs.md) · [Неделя работы публикатора](can-rtsp-endurance.md) · [Измерения](benchmarks.md)

## Сборка и запуск

| Платформа | Проверенная архитектура | Нативный результат |
| --- | --- | --- |
| **Linux** | x86-64 | ELF executable |
| **macOS** | ARM64 / Apple Silicon | Mach-O executable |
| **Windows** | x86-64 | PE `.exe` |

Для сборки нужны Python и Clang на целевой платформе. Готовая программа работает без них.
[Требования к системе](getting-started.md)

## Дальше

[Справочник API](api.md) · [Как выбрать сетевую модель](networking.md) · [Исследования](research.md) ·
[План разработки](roadmap.md) · [Лицензия](license.md)
