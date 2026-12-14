# Консоль, аргументы и файлы

[Все разделы API](api.md) · [Подробное руководство](io-model.md)

## Вывод

Функции с префиксом `err` пишут в стандартный поток ошибок, остальные — в стандартный вывод. Варианты `println` и `errln` добавляют перевод строки. Для произвольных байтов передавайте `View<u8>` в `write_bytes` или `err_bytes`. Пример есть в [быстром старте](getting-started.md).

### console.write

```liza
console.write(text:Text)->Result<u64,IoFailure>:io
```

### console.write_bytes

```liza
console.write_bytes(data:View<u8>)->Result<u64,IoFailure>:io
```

### console.println

```liza
console.println(text:Text)->Result<u64,IoFailure>:io
```

### console.print_u64

```liza
console.print_u64(value:u64)->Result<u64,IoFailure>:io
```

### console.print_i64

```liza
console.print_i64(value:i64)->Result<u64,IoFailure>:io
```

### console.err

```liza
console.err(text:Text)->Result<u64,IoFailure>:io
```

### console.err_bytes

```liza
console.err_bytes(data:View<u8>)->Result<u64,IoFailure>:io
```

### console.errln

```liza
console.errln(text:Text)->Result<u64,IoFailure>:io
```

### console.err_u64

```liza
console.err_u64(value:u64)->Result<u64,IoFailure>:io
```

### console.err_i64

```liza
console.err_i64(value:i64)->Result<u64,IoFailure>:io
```

## Аргументы

Индекс 0 соответствует программе. Обработайте `None` перед использованием аргумента. Для пути передавайте результат `path_arg` в файловую операцию. [Пример разбора аргументов](cli.md).

### cli.count

```liza
cli.count()->u32:io
```

### cli.arg

```liza
cli.arg(index:u32)->Option<Arg>:io
```

### cli.path_arg

```liza
cli.path_arg(index:u32)->Option<Path>:io
```

### cli.equals

```liza
cli.equals(arg:Arg, text:Text)->bool
```

### cli.ascii_at

```liza
cli.ascii_at(arg:Arg,index:u32)->Option<u8>
```

## Чтение и запись

Для небольшого файла по текстовому пути есть `file.read`. Для последовательного чтения откройте файл и проверяйте `chunk.eof` после каждого вызова. Передавайте только заполненную часть буфера. Проверьте результат записи, сброса и закрытия по отдельности. Вызов `file.close(move handle)` потребляет файл. [Пример копирования](file-output.md).

### file.read

```liza
file.read(path:Text)->Result<FileBuffer,FileFailure>:io
```

### file.open

```liza
file.open(path:Text)->Result<File,FileError>:io
```

### file.read_chunk

```liza
file.read_chunk(handle:File)->Result<FileChunk,FileFailure>:io
```

### file.open_path

```liza
file.open_path(path:Path)->Result<File,FileError>:io
```

### file.open_utf8

```liza
file.open_utf8(path:View<u8>)->Result<File,FileError>:io
```

### file.create_path

```liza
file.create_path(path:Path)->Result<File,FileCreateError>:io
```

### file.create_utf8

```liza
file.create_utf8(path:View<u8>)->Result<File,FileCreateError>:io
```

### file.write_chunk

```liza
file.write_chunk(handle:File, data:View<u8>)->Result<u32,FileWriteFailure>:io
```

### file.flush

```liza
file.flush(handle:File)->Result<u32,FileWriteError>:io
```

### file.close

```liza
file.close(handle:File)->Result<u32,FileError>:io
```

## Файловая система

Для пути из аргументов используйте вариант с `Path`, для байтов UTF-8 — с окончанием `_utf8`. Операция `stat` возвращает сведения об объекте, `mkdir` создаёт каталог, `remove` удаляет объект. [Ограничения](child-process.md).

### file.stat

```liza
file.stat(path:Path)->Result<FileInfo,FsError>:io
```

### file.mkdir

```liza
file.mkdir(path:Path)->Result<u32,FsError>:io
```

### file.remove

```liza
file.remove(path:Path)->Result<u32,FsError>:io
```

### file.stat_utf8

```liza
file.stat_utf8(path:View<u8>)->Result<FileInfo,FsError>:io
```

### file.mkdir_utf8

```liza
file.mkdir_utf8(path:View<u8>)->Result<u32,FsError>:io
```

### file.remove_utf8

```liza
file.remove_utf8(path:View<u8>)->Result<u32,FsError>:io
```
