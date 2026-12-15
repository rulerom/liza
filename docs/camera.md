---
description: "HTTPS-сервер на Liza с сертификатом домена и трансляция RTSP-камеры через WebRTC в одном процессе."
---

# Камера в браузере

[Программа на Liza](https://github.com/rulerom/liza/blob/main/examples/apps/camera_webrtc.liza)
отдаёт страницу по HTTPS, подключается к RTSP-камере и передаёт H.264
одному зрителю без перекодирования. На машине с доступом к камере запускается
один процесс. Он использует OpenSSL 3 и динамическую библиотеку libdatachannel.
Python нужен при сборке.

```mermaid
sequenceDiagram
    participant B as Браузер
    box Один процесс
        participant L as Liza
        participant W as libdatachannel
    end
    participant C as RTSP-камера
    B->>L: HTTPS GET /
    L-->>B: Страница просмотра
    B->>L: GET /offer
    L-->>B: SDP offer
    B->>L: POST /answer с SDP
    B->>W: ICE и DTLS
    L->>C: OPTIONS, DESCRIBE, SETUP, PLAY
    C-->>L: RTP с H.264 через TCP
    L->>W: SPS, PPS и RTP с первого IDR
    W-->>B: SRTP через UDP
    B->>W: stop по каналу данных
    L->>C: TEARDOWN
```

Liza управляет обоими соединениями через Reactor, разбирает SDP камеры,
проверяет RTP и меняет PT, SSRC и sequence. Временная метка видео сохраняется.
При разрыве последовательности программа ждёт следующий IDR. Встроенная
libdatachannel согласует WebRTC-соединение и защищает медиапоток.
Обмен SDP на порту 18443 специфичен для этой страницы.

## Сборка

Пример проверен на macOS с Apple Silicon. Установите [инструменты Liza](getting-started.md),
CMake, Git и [OpenSSL 3](tls-transport.md). Выполните из корня репозитория
в одном терминале. Скорректируйте путь OpenSSL для своей установки.

```sh
umask 077
root="$PWD"
work=$(mktemp -d)
echo "$work"
export LIZA_OPENSSL_PREFIX=/opt/homebrew/opt/openssl@3
git clone --branch v0.23.2 --depth 1 --recursive --shallow-submodules \
  https://github.com/paullouisageneau/libdatachannel.git "$work/src"
cmake -S "$work/src" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DOPENSSL_ROOT_DIR="$LIZA_OPENSSL_PREFIX" \
  -DNO_TESTS=ON -DNO_EXAMPLES=ON -DNO_WEBSOCKET=ON -DCMAKE_INSTALL_PREFIX="$work/rtc"
cmake --build "$work/build" --target install -j 4
python3 demos/camera/build.py --prefix "$work/rtc" -o "$work/camera"
cp demos/camera/viewer.html "$work/index.html"
cd "$work"
```

Сборщик подключает шесть функций из `demos/camera/peer.c` только для этого
приложения. Обычная команда `liza build` не знает пространства имён `rtc`.
Оставьте каталог `rtc/lib` на месте. Для постоянной установки выберите
приватный рабочий каталог вне временного хранилища до сборки.

## Сертификат и адрес камеры

Сохраните цепочку сертификатов для домена в `fullchain.pem` и соответствующий
закрытый ключ PEM без парольной фразы в `privkey.pem`. Ограничьте доступ
командой `chmod 600 privkey.pem`. [tls.server](api-tls.md) загружает пару
при старте и для каждого нового соединения. Выпуск и продление выполняются
отдельно. Имя в адресе страницы должно входить в SAN сертификата.

Для теста на localhost в пустом рабочем каталоге можно создать временную пару.
Для ручного просмотра используйте сертификат, которому доверяет браузер.

```sh
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes \
  -days 1 -subj /CN=localhost -addext subjectAltName=DNS:localhost \
  -keyout privkey.pem -out fullchain.pem
```

Запишите в `camera.url` одну строку с адресом камеры, заменив пример своим.
Поддерживаются числовой IPv4, необязательный порт (по умолчанию 554)
и путь без логина и пароля. Нужен RTSP interleaved TCP, H.264 с
`packetization-mode=1` и SPS/PPS в SDP. Выберите совместимый с браузером
профиль Constrained Baseline без B-кадров.

```sh
echo rtsp://192.0.2.10:554/stream1 >camera.url
./camera
```

Откройте `https://localhost:18443/` и нажмите «Подключиться».
Кнопка «Отключиться» завершает просмотр и позволяет подключиться снова.

## Проверка без камеры

Вместо физической камеры можно запустить тестовый RTSP-источник.
Для этого варианта понадобятся MediaMTX v1.22.1 и FFmpeg. В конфигурации
`source.yml` выдача WebRTC отключена. Запустите команды из корня репозитория
в двух терминалах.

```sh
mediamtx demos/camera/source.yml
```

```sh
ffmpeg -re -f lavfi -i testsrc2=size=480x270:rate=15 \
  -c:v libx264 -profile:v baseline -preset ultrafast -tune zerolatency -g 15 \
  -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:18554/live
```

В рабочем каталоге выполните проверку с Node.js и Chrome. Скрипт открывает
два последовательных сеанса в отдельном профиле. Во время просмотра он
проверяет доступность страницы, отказ второму зрителю и рост счётчика кадров. Для тестовой пары он разрешает конкретный публичный ключ.

```sh
echo rtsp://127.0.0.1:18554/live >camera.url
./camera &
pid=$!
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  node "$root/demos/camera/smoke.mjs"
kill "$pid"
```

## Границы демо

- По умолчанию HTTPS слушает loopback. Для своего домена в закрытой сети
  направьте DNS на машину с приложением, установите сертификат домена
  и запустите `./camera --public`. Зритель должен иметь доступ к TCP 18443
  и прямому UDP-соединению ICE. STUN-серверы и TURN не настроены.
- Авторизации зрителя нет. Ограничьте доступ доверенной сетью или VPN.
  Адрес камеры читается из локального файла. Браузер не задаёт источник.
- Во время просмотра страница остаётся доступной. Второй зритель при попытке
  подключения получает HTTP 409. Чтобы сменить вкладку, сначала нажмите
  «Отключиться» в первой. На подключение WebRTC отведено 10 секунд.
  Сервер обрабатывает HTTPS-запросы последовательно. В ожидании зрителя
  лимит составляет 5 секунд, во время просмотра — 300 мс на запрос.
  Медленное HTTPS-соединение на это время может задержать обработку RTP. Запрос и ответ ограничены 8192 байтами каждый.
- При отказе камеры проверьте журнал процесса. Код 11 означает ошибку SDP,
  12 — несовместимый SETUP, 21 — тайм-аут RTSP, 22 — отсутствие RTP в течение
  10 секунд, 31 — ошибку установления WebRTC. Для новой попытки подключитесь
  заново. Аудио, транскодирование и автоматический реконнект не реализованы.
