# TCP, UDP и Reactor

[Все разделы API](api.md) · [Подробное руководство](reactor.md)

## Адреса, часы и случайные числа

Адрес состоит из четырёх октетов и порта. Для вычисления интервалов используйте монотонные миллисекунды. При ошибке получения случайных байтов остановите операцию, которой они нужны.

### net.ipv4

```liza
net.ipv4(a:u8,b:u8,c:u8,d:u8,port:u16)->net.Address
```

### net.ipv4_bits

```liza
net.ipv4_bits(address:net.Address)->u32
```

### net.monotonic_ms

```liza
net.monotonic_ms()->Result<u64,ReactorError>:io
```

### net.random_u32

```liza
net.random_u32()->Result<u32,NetError>:io
```

## Блокирующий TCP

Получите поток из слушающего сокета. Чтение возвращает буфер даже при ошибке. Нулевое число прочитанных байтов означает конец потока. При частичной записи сдвиньте начало на фактическое число байтов. Закройте каждый поток и слушающий сокет через `move`. [Пример TCP](tcp.md).

### net.listen

```liza
net.listen(port:u16)->Result<net.Listener,NetError>:io
```

### net.accept

```liza
net.accept(listener:net.Listener)->Result<net.Stream,NetError>:io
```

### net.local_port

```liza
net.local_port(listener:net.Listener)->Result<u16,NetError>:io
```

### net.read

```liza
net.read(stream:net.Stream,buffer:memory.Buffer<u8>)->(memory.Buffer<u8>,Result<u32,NetError>):io
```

### net.write

```liza
net.write(stream:net.Stream,data:View<u8>,start:u32,count:u32)->Result<u32,NetError>:io
```

### net.close_stream

```liza
net.close_stream(stream:net.Stream)->Result<u32,NetError>:io
```

### net.close_listener

```liza
net.close_listener(listener:net.Listener)->Result<u32,NetError>:io
```

## Отдельный UDP-сокет

Привяжите сокет к локальному адресу. При порте 0 узнайте выбранный порт через `udp_port`. Из результата приёма извлеките длину и адрес отправителя. Пустая датаграмма допустима. При `Truncated` отбросьте неполный пакет. Завершите через `udp_close(move socket)`. [Пример UDP](udp.md).

### net.udp_bind

```liza
net.udp_bind(address:net.Address)->Result<net.DatagramSocket,UdpError>:io
```

### net.udp_port

```liza
net.udp_port(socket:net.DatagramSocket)->Result<u16,UdpError>:io
```

### net.udp_close

```liza
net.udp_close(socket:net.DatagramSocket)->Result<u32,UdpError>:io
```

### net.udp_send

```liza
net.udp_send(socket:net.DatagramSocket,data:View<u8>,start:u32,count:u32,address:net.Address)->Result<u32,UdpError>:io
```

### net.udp_length

```liza
net.udp_length(meta:u64)->u32
```

### net.udp_source_ip

```liza
net.udp_source_ip(meta:u64)->u32
```

### net.udp_source_port

```liza
net.udp_source_port(meta:u64)->u16
```

### net.udp_receive

```liza
net.udp_receive(socket:net.DatagramSocket,buffer:memory.Buffer<u8>)->(memory.Buffer<u8>,Result<u64,UdpError>):io
```

## UDP в Reactor

Создайте Reactor с локальным адресом и вместимостью для соединений. Вызов `replace_connected` заменяет UDP-сокет и закрепляет адрес получателя. Закрытие через `close_endpoint` сохраняет сам Reactor. Приём возвращает владельца буфера и те же метаданные, что `udp_receive`.

### net.reactor_udp_create

```liza
net.reactor_udp_create(address:net.Address,capacity:u32)->Result<net.Reactor,ReactorError>:io,alloc
```

### net.reactor_udp_replace_connected

```liza
net.reactor_udp_replace_connected(reactor:net.Reactor,address:net.Address)->Result<u32,ReactorError>:io
```

### net.reactor_udp_close_endpoint

```liza
net.reactor_udp_close_endpoint(reactor:net.Reactor)->Result<u32,ReactorError>:io
```

### net.reactor_udp_port

```liza
net.reactor_udp_port(reactor:net.Reactor)->Result<u16,UdpError>:io
```

### net.reactor_udp_send

```liza
net.reactor_udp_send(reactor:net.Reactor,data:View<u8>,start:u32,count:u32,address:net.Address)->Result<u32,UdpError>:io
```

Передайте Reactor, представление байтов, начальное смещение, число байтов и адрес назначения.
Диапазон должен помещаться в представлении. Для подключённого сокета укажите
закреплённого получателя. Несовпадение адреса даёт `UdpError.InvalidRange`.
Владение Reactor сохраняется. Успех подтверждает принятие датаграммы локальной ОС.
При `WouldBlock` сохраните данные до следующей попытки.

Пример отправляет четыре байта на собственный локальный порт.
Сохраните код как `ping.liza` и выполните `python3 -m liza run ping.liza`.
Код выхода 0 означает успешную отправку и закрытие. Приём здесь не проверяется.

```liza
fn main()->u32:io,alloc {
    match net.reactor_udp_create(net.ipv4(127,0,0,1,0),1) {
        Err(e)=>{return 1}
        Ok(r)=>{
            var code:u32=0
            match net.reactor_udp_port(r) {
                Err(e)=>{code=2}
                Ok(port)=>{
                    target=net.ipv4(127,0,0,1,port)
                    match net.reactor_udp_send(r,b"PING",0,4,target) {
                        Err(e)=>{code=3}
                        Ok(n)=>{if n!=4 {code=4}}
                    }
                }
            }
            match net.reactor_close(move r) {
                Err(e)=>{return 5}
                Ok(done)=>{return code}
            }
        }
    }
}
```

### net.reactor_udp_receive

```liza
net.reactor_udp_receive(reactor:net.Reactor,buffer:memory.Buffer<u8>)->(memory.Buffer<u8>,Result<u64,UdpError>):io
```

## Соединения и готовность

Создайте Reactor, назначьте интересующие события через `reactor_interest`, затем вызовите `reactor_poll` с тайм-аутом в миллисекундах и проверьте `reactor_ready`. После `WouldBlock` сохраните позицию и дождитесь готовности. Вызов `reactor_disconnect` закрывает одно соединение, `reactor_close(move reactor)` завершает работу владельца.

### net.reactor_create

```liza
net.reactor_create(port:u16,capacity:u32)->Result<net.Reactor,ReactorError>:io,alloc
```

### net.reactor_accept

```liza
net.reactor_accept(reactor:net.Reactor)->Result<net.Connection,ReactorError>:io
```

### net.reactor_close

```liza
net.reactor_close(reactor:net.Reactor)->Result<u32,ReactorError>:io,alloc
```

### net.reactor_port

```liza
net.reactor_port(reactor:net.Reactor)->Result<u32,ReactorError>:io
```

### net.reactor_poll

```liza
net.reactor_poll(reactor:net.Reactor,timeout_ms:u32)->Result<u32,ReactorError>:io
```

### net.reactor_interest

```liza
net.reactor_interest(reactor:net.Reactor,id:net.Connection,flags:u32)->Result<u32,ReactorError>:io
```

### net.reactor_ready

```liza
net.reactor_ready(reactor:net.Reactor,id:net.Connection)->Result<u32,ReactorError>:io
```

### net.reactor_disconnect

```liza
net.reactor_disconnect(reactor:net.Reactor,id:net.Connection)->Result<u32,ReactorError>:io
```

### net.reactor_write

```liza
net.reactor_write(reactor:net.Reactor,id:net.Connection,data:View<u8>,start:u32,count:u32)->Result<u32,ReactorError>:io
```

### net.reactor_connect

```liza
net.reactor_connect(reactor:net.Reactor,port:u16)->Result<net.Connection,ReactorError>:io
```

### net.reactor_finish_connect

```liza
net.reactor_finish_connect(reactor:net.Reactor,id:net.Connection)->Result<bool,ReactorError>:io
```

### net.reactor_shutdown_write

```liza
net.reactor_shutdown_write(reactor:net.Reactor,id:net.Connection)->Result<u32,ReactorError>:io
```

### net.reactor_create_at

```liza
net.reactor_create_at(address:net.Address,capacity:u32)->Result<net.Reactor,ReactorError>:io,alloc
```

### net.reactor_connect_at

```liza
net.reactor_connect_at(reactor:net.Reactor,address:net.Address)->Result<net.Connection,ReactorError>:io
```

### net.reactor_watch_shutdown

```liza
net.reactor_watch_shutdown(reactor:net.Reactor)->Result<u32,ReactorError>:io
```

### net.reactor_shutdown_requested

```liza
net.reactor_shutdown_requested(reactor:net.Reactor)->Result<u32,ReactorError>:io
```

### net.reactor_stop_accepting

```liza
net.reactor_stop_accepting(reactor:net.Reactor)->Result<u32,ReactorError>:io
```

### net.reactor_read

```liza
net.reactor_read(reactor:net.Reactor,id:net.Connection,buffer:memory.Buffer<u8>,start:u32,count:u32)->(memory.Buffer<u8>,Result<u32,ReactorError>):io
```

### net.connection_slot

```liza
net.connection_slot(id:net.Connection)->u32
```

## Границы сообщений

Установите предел длины тела. Передавайте в `feed` диапазон входных байтов и учитывайте, сколько из них обработано. При EOF вызовите `finish`. Функция `header` кодирует длину четырьмя байтами. [Сервер сообщений](message-server.md).

### framing.create

```liza
framing.create(limit:u32)->FrameState
```

### framing.feed

```liza
framing.feed(state:FrameState,data:View<u8>,start:u32,count:u32)->Result<FrameStep,FrameError>
```

### framing.finish

```liza
framing.finish(state:FrameState)->Result<u32,FrameError>
```

### framing.header

```liza
framing.header(length:u32)->[u8;4]
```
