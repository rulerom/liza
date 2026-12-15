---
description: "Запуск HTTPS-сервера на Liza с сертификатом домена и просмотр RTSP-камеры через WebRTC."
---

# Камера в браузере

[Сервер на Liza](https://github.com/rulerom/liza/blob/main/examples/apps/camera_https.liza)
принимает соединение через Reactor, выполняет TLS-handshake и отдаёт страницу
с кнопкой просмотра. Для видео запустите рядом MediaMTX. Он подключается к
камере по запросу зрителя и передаёт H.264 без перекодирования.

```mermaid
sequenceDiagram
    participant B as Браузер
    participant L as Liza
    participant M as MediaMTX
    participant C as RTSP-камера
    B->>L: HTTPS GET / на порту 18443
    L-->>B: HTML и JavaScript
    B->>M: HTTPS POST /camera/whep на порту 8889
    M->>C: RTSP через TCP
    C-->>M: RTP с H.264
    M-->>B: SDP с параметрами соединения
    M-->>B: WebRTC через UDP
```

Браузер получает только адрес WebRTC-шлюза. Адрес камеры и её учётные
данные остаются в локальном файле конфигурации. Для первого запуска
используйте компьютер с браузером и оставьте все службы на loopback.

## Сборка и сертификат

Понадобятся [инструменты сборки Liza](getting-started.md), [OpenSSL 3](tls-transport.md)
и исполняемый файл MediaMTX в PATH. Конфигурация проверена с MediaMTX v1.22.1.
Из корня репозитория выполните команды для macOS или Linux.

```sh
umask 077
work=$(mktemp -d)
echo "$work"
python3 -m liza build --project-root examples examples/apps/camera_https.liza -O 2 -o "$work/camera"
cp demos/camera/index.html demos/camera/*.yml "$work/"
cd "$work"
```

Поместите в рабочий каталог цепочку сертификатов `fullchain.pem` и соответствующий
закрытый ключ `privkey.pem` в PEM без парольной фразы. Ограничьте доступ к ключу
командой `chmod 600 privkey.pem`. Для localhost можно создать временную пару
командой OpenSSL 3 в пустом каталоге без действующих сертификатов.

```sh
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes \
  -days 1 -subj /CN=localhost -addext subjectAltName=DNS:localhost \
  -keyout privkey.pem -out fullchain.pem
```

Для просмотра браузер должен доверять сертификату на обоих HTTPS-портах.
Для локальной разработки удобно использовать сертификат от уже доверенного
тестового центра. Самоподписанную пару можно проверить через curl с явным CA.

## Источник видео

Для реальной камеры укажите в рабочей копии `mediamtx.yml` в поле
`paths.camera.source` адрес RTSP-потока с совместимым с браузером H.264.
Выберите профиль без B-кадров. Не добавляйте конфигурацию с паролем в Git.

Для проверки без камеры оставьте адрес по умолчанию. В двух отдельных
терминалах из рабочего каталога запустите тестовый RTSP-сервер
и генератор видео. FFmpeg нужен только для этой проверки.

```sh
mediamtx source.yml
```

```sh
ffmpeg -re -f lavfi -i testsrc2=size=480x270:rate=15 \
  -c:v libx264 -profile:v baseline -preset ultrafast -tune zerolatency -g 15 \
  -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:18554/live
```

## Просмотр

Запустите каждый процесс в своём терминале из того же рабочего каталога.

```sh
mediamtx mediamtx.yml
```

```sh
./camera
```

Проверьте страницу командой `curl --cacert fullchain.pem https://localhost:18443/`.
Откройте `https://localhost:18443/` и нажмите кнопку просмотра.
Если страница открылась, но видео нет, проверьте ответ на POST в инструментах
разработчика. Ожидается HTTP 201. При успешном ответе проверьте доступность
UDP 8189 и счётчик framesDecoded в статистике WebRTC. Для остановки процессов
нажмите Ctrl+C в каждом терминале.

## Свой домен в закрытой сети

В демо нет авторизации зрителя. Любой, кому доступен WHEP, может запросить
поток. Ограничьте доступ к TCP 18443, TCP 8889 и UDP 8189 доверенной сетью
или VPN. Список разрешённых источников CORS управляет запросами браузера
и не заменяет проверку прав.

1. Настройте DNS, например `camera.example.org`, на доступный зрителю адрес
   машины. Установите сертификат с этим DNS-именем в SAN и его ключ.
2. В `mediamtx.yml` измените `webrtcAddress` на `0.0.0.0:8889`,
   `webrtcLocalUDPAddress` на `0.0.0.0:8189`, а в `webrtcAdditionalHosts`
   укажите доступный зрителю IP машины вместо loopback.
3. Задайте `webrtcAllowOrigins: ["https://camera.example.org:18443"]`.
   Перезапустите MediaMTX и запустите `./camera --public`.
4. Откройте `https://camera.example.org:18443/`. Страница использует
   то же имя для WHEP на порту 8889.

Сервер обслуживает по одному HTTPS-соединению с лимитом 5 секунд.
Он принимает только `GET / HTTP/1.1`, ограничивает заголовки запроса и весь
ответ по отдельности до 8192 байт. Страница загружается при запуске.
[tls.server](api-tls.md) читает пару PEM при запуске и для каждого нового
соединения. После согласованной замены файлов перезапустите оба процесса.
Выпуск и продление сертификатов выполняются отдельно. Демо не настраивает
TURN и не гарантирует соединение через произвольный NAT.
