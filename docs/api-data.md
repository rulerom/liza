# UTF-8 и JSON

[Все разделы API](api.md) · [Подробное руководство](json-access.md)

## Текст

Позиции и границы диапазона задаются в байтах. Для обхода используйте `next`, для подсчёта кодовых точек — `count`. Проверяйте границы до выделения среза. [Ошибки UTF-8](utf8.md).

### utf8.next

```liza
utf8.next(data:View<u8>, index:u32)->Result<Option<Utf8Step>,Utf8Error>
```

### utf8.count

```liza
utf8.count(data:View<u8>)->Result<u32,Utf8Error>
```

### utf8.validate

```liza
utf8.validate(data:View<u8>)->Result<Utf8Done,Utf8Error>
```

### utf8.is_boundary

```liza
utf8.is_boundary(data:View<u8>, index:u32)->Result<bool,Utf8Error>
```

### utf8.range

```liza
utf8.range(data:View<u8>, start:u32, end:u32)->Result<Utf8Range,Utf8Error>
```

## Потоковый текст

Сохраняйте состояние между частями входа. На конце потока вызовите `finish`, чтобы обнаружить незавершённую последовательность. [Пример чтения файла](utf8-stream.md).

### utf8_stream.create

```liza
utf8_stream.create()->Utf8StreamState
```

### utf8_stream.feed

```liza
utf8_stream.feed(state:Utf8StreamState, data:View<u8>)->Utf8StreamState
```

### utf8_stream.feed_byte

```liza
utf8_stream.feed_byte(state:Utf8StreamState,byte:u8)->Utf8StreamState
```

### utf8_stream.finish

```liza
utf8_stream.finish(state:Utf8StreamState)->Result<u64,Utf8StreamError>
```

### utf8_stream.status

```liza
utf8_stream.status(state:Utf8StreamState)->Option<Utf8StreamError>
```

## Проверка JSON

Начните с `create`. Сохраняйте результат `feed` или передавайте состояние через `borrow mut` в `feed_mut`. Проверяйте завершённость документа через `finish`. [Потоковый валидатор](json.md).

### json.create

```liza
json.create()->JsonState
```

### json.feed

```liza
json.feed(state:JsonState,data:View<u8>)->JsonState
```

### json.feed_mut

```liza
json.feed_mut(borrow mut n:JsonState,data:View<u8>)->u32
```

### json.status

```liza
json.status(s:JsonState)->Option<JsonError>
```

### json.finish

```liza
json.finish(state:JsonState)->Result<u64,JsonError>
```

## Чтение JSON

Передайте буфер через `move` и задайте длину документа и ограничения. При выборе поля или элемента заберите документ из `JsonRead` даже при ошибке. Возвращайтесь к корню через `root`. Отсутствующее поле даёт `Missing`, значение null имеет собственный вид. В конце верните буфер через `into_buffer` или освободите документ через `release`.

### json.parse

```liza
json.parse(storage:memory.Buffer<u8>,length:u32,limits:JsonLimits)->JsonRead
```

### json.root

```liza
json.root(document:JsonDocument)->JsonDocument
```

### json.kind

```liza
json.kind(borrow document:JsonDocument)->Result<JsonKind,JsonAccessError>
```

### json.field

```liza
json.field(document:JsonDocument,key:View<u8>)->JsonRead
```

### json.index

```liza
json.index(document:JsonDocument,index:u32)->JsonRead
```

### json.array_length

```liza
json.array_length(borrow document:JsonDocument)->Result<u32,JsonAccessError>
```

### json.read_bool

```liza
json.read_bool(borrow document:JsonDocument)->Result<bool,JsonAccessError>
```

### json.read_i64

```liza
json.read_i64(borrow document:JsonDocument)->Result<i64,JsonAccessError>
```

### json.read_u64

```liza
json.read_u64(borrow document:JsonDocument)->Result<u64,JsonAccessError>
```

### json.decode_string

```liza
json.decode_string(document:JsonDocument,output:memory.Buffer<u8>)->JsonDecoded
```

### json.into_buffer

```liza
json.into_buffer(document:JsonDocument)->memory.Buffer<u8>
```

### json.release

```liza
json.release(document:JsonDocument)->u32
```

## Запись JSON

Передайте буфер, предел длины и глубины. Каждый шаг принимает владельца и возвращает его вместе с результатом. В объекте перед значением запишите ключ. После закрытия контейнеров вызовите `finish_writer` и используйте только записанный диапазон.

### json.writer

```liza
json.writer(storage:memory.Buffer<u8>,max_output:u32,max_depth:u32)->JsonWritten
```

### json.writer_length

```liza
json.writer_length(borrow writer:JsonWriter)->u32
```

### json.write_string

```liza
json.write_string(writer:JsonWriter,value:View<u8>)->JsonWritten
```

### json.write_null

```liza
json.write_null(writer:JsonWriter)->JsonWritten
```

### json.write_bool

```liza
json.write_bool(writer:JsonWriter,value:bool)->JsonWritten
```

### json.write_u64

```liza
json.write_u64(writer:JsonWriter,value:u64)->JsonWritten
```

### json.write_i64

```liza
json.write_i64(writer:JsonWriter,value:i64)->JsonWritten
```

### json.key

```liza
json.key(writer:JsonWriter,key:View<u8>)->JsonWritten
```

### json.begin_object

```liza
json.begin_object(writer:JsonWriter)->JsonWritten
```

### json.begin_array

```liza
json.begin_array(writer:JsonWriter)->JsonWritten
```

### json.end_object

```liza
json.end_object(writer:JsonWriter)->JsonWritten
```

### json.end_array

```liza
json.end_array(writer:JsonWriter)->JsonWritten
```

### json.finish_writer

```liza
json.finish_writer(writer:JsonWriter)->JsonOutput
```
