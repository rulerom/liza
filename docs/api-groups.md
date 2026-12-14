# Группы, потоки и каналы

[Все разделы API](api.md) · [Подробное руководство](scoped-groups.md)

## Группы

Передайте настройки одной или двух групп. Вызов ждёт завершения участников. Сетевые операции выполняет обработчик со своим Reactor. Чтение возвращает переданный буфер даже при ошибке. [Роли и ограничения UDP](sg4-a1-udp.md).

### groups.run

```liza
groups.run(config:GroupConfig)->Result<GroupRun,GroupError>:io,alloc
```

### groups.send

```liza
groups.send(value:u32)->GroupPublication:io
```

### groups.listen

```liza
groups.listen(port:u16)->Result<u32,ReactorError>:io,alloc
```

### groups.next

```liza
groups.next()->Result<GroupEvent,ReactorError>:io
```

### groups.port

```liza
groups.port()->Result<u32,ReactorError>:io
```

### groups.accept

```liza
groups.accept()->Result<net.Connection,ReactorError>:io
```

### groups.connect

```liza
groups.connect(port:u16)->Result<net.Connection,ReactorError>:io
```

### groups.finish_connect

```liza
groups.finish_connect(id:net.Connection)->Result<bool,ReactorError>:io
```

### groups.interest

```liza
groups.interest(id:net.Connection,flags:u32)->Result<u32,ReactorError>:io
```

### groups.ready

```liza
groups.ready(id:net.Connection)->Result<u32,ReactorError>:io
```

### groups.disconnect

```liza
groups.disconnect(id:net.Connection)->Result<u32,ReactorError>:io
```

### groups.stop_accepting

```liza
groups.stop_accepting()->Result<u32,ReactorError>:io
```

### groups.write

```liza
groups.write(id:net.Connection,data:View<u8>,start:u32,count:u32)->Result<u32,ReactorError>:io
```

### groups.udp_bind

```liza
groups.udp_bind(address:net.Address)->Result<u32,ReactorError>:io,alloc
```

### groups.udp_port

```liza
groups.udp_port()->Result<u16,UdpError>:io
```

### groups.udp_send

```liza
groups.udp_send(data:View<u8>,start:u32,count:u32,address:net.Address)->Result<u32,UdpError>:io
```

### groups.run_pair

```liza
groups.run_pair(a:GroupConfig,b:GroupConfig)->GroupPairRun:io,alloc
```

### groups.udp_receive

```liza
groups.udp_receive(buffer:memory.Buffer<u8>)->(memory.Buffer<u8>,Result<u64,UdpError>):io
```

### groups.read

```liza
groups.read(id:net.Connection,buffer:memory.Buffer<u8>,start:u32,count:u32)->(memory.Buffer<u8>,Result<u32,ReactorError>):io
```

### groups.stop

```liza
groups.stop()->u32:io
```

### groups.stopping

```liza
groups.stopping()->u32:io
```

### groups.busy

```liza
groups.busy()->u32:io
```

## Изолированные потоки

Укажите от 1 до 8 исполнителей. Вызов ожидает завершения. [Точка входа и результат](scoped-workers.md).

### workers.run

```liza
workers.run(count:u32)->u64:io
```

## Канал

Задайте вместимость и бюджет. Один отправитель и один получатель обмениваются значениями `u32`. [Коды возврата и порядок остановки](scoped-channels.md).

### channels.run

```liza
channels.run(capacity:u32,budget:u64)->Result<ChannelRun,ChannelError>:io,alloc
```

### channels.send

```liza
channels.send(value:u32)->u32:io
```

### channels.receive

```liza
channels.receive()->u64:io
```
