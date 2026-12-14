# TLS и HMAC

[Все разделы API](api.md) · [Подробное руководство](tls-transport.md)

## Установка соединения

Передайте имя сервера или IP для проверки сертификата, бюджет и монотонные отметки времени в миллисекундах. Показатель `managed_bytes` не включает все расходы OpenSSL. Если проверка сервера завершилась ошибкой, прекратите подключение.

### tls.managed_bytes

```liza
tls.managed_bytes()->u64
```

### tls.create

```liza
tls.create(peer:View<u8>,budget:u64,now:u64,deadline:u64)->Result<tls.Session,TlsError>:io,alloc
```

### tls.create_with_ca

```liza
tls.create_with_ca(peer:View<u8>,ca:View<u8>,budget:u64,now:u64,deadline:u64)->Result<tls.Session,TlsError>:io,alloc
```

### tls.handshake

```liza
tls.handshake(session:tls.Session,now:u64)->Result<TlsStep,TlsError>:io
```

## Передача и завершение

Передавайте шифротекст из TCP в `feed`, а из `drain` — в TCP. Для открытых данных используйте `read` и `write`. Вызовы чтения и выгрузки возвращают буфер. При частичной операции учитывайте `count`. После `shutdown` отправьте оставшийся шифротекст. Вызовите `tls.destroy(move session)` один раз.

### tls.shutdown

```liza
tls.shutdown(session:tls.Session,now:u64)->Result<TlsStep,TlsError>:io
```

### tls.eof

```liza
tls.eof(session:tls.Session,now:u64)->Result<TlsStep,TlsError>:io
```

### tls.write

```liza
tls.write(session:tls.Session,data:View<u8>,start:u32,count:u32,now:u64)->Result<TlsStep,TlsError>:io
```

### tls.feed

```liza
tls.feed(session:tls.Session,data:View<u8>,start:u32,count:u32,now:u64)->Result<TlsStep,TlsError>:io
```

### tls.read

```liza
tls.read(session:tls.Session,data:memory.Buffer<u8>,start:u32,count:u32,now:u64)->TlsRead:io
```

### tls.drain

```liza
tls.drain(session:tls.Session,data:memory.Buffer<u8>,start:u32,count:u32,now:u64)->TlsRead:io
```

### tls.destroy

```liza
tls.destroy(session:tls.Session)->Result<u32,TlsError>:io,alloc
```

## Аутентификация сообщений

Передайте ключ и данные как представления байтов. При успехе результат содержит 32 байта HMAC-SHA256. При ошибке не отправляйте неподписанное сообщение.

### hmac.sha256

```liza
hmac.sha256(key:View<u8>,data:View<u8>)->Result<[u8;32],HmacError>:io,alloc
```
