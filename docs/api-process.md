# Дочерние процессы

[Все разделы API](api.md) · [Подробное руководство](child-process.md)

## Запуск

Выберите наследование окружения, добавьте аргументы по одному и задайте изменения окружения дочернего процесса. Сохраняйте обновлённую команду при каждом успехе. Укажите абсолютный путь к программе. Оболочка не запускается.

### process.command

```liza
process.command(inherit_environment:bool)->ProcessCommand
```

### process.argument

```liza
process.argument(command:ProcessCommand,value:View<u8>)->Result<ProcessCommand,ProcessError>
```

### process.environment

```liza
process.environment(command:ProcessCommand,name:View<u8>,value:View<u8>)->Result<ProcessCommand,ProcessError>
```

### process.spawn

```liza
process.spawn(executable:Path,command:ProcessCommand)->Result<process.Child,ProcessError>:io,alloc
```

## Ожидание и закрытие

В цикле событий используйте `try_wait`. Результат `Ok(None)` означает, что подтверждения завершения пока нет. После `terminate` или `kill` сохраните владельца и дождитесь завершения. На Windows мягкая остановка возвращает `Unsupported`. Если `close(move child)` не удался, извлеките владельца из `ProcessCloseFailure`. [Примеры управления процессом](child-process.md).

### process.try_wait

```liza
process.try_wait(child:process.Child)->Result<Option<ProcessExit>,ProcessError>:io
```

### process.wait

```liza
process.wait(child:process.Child)->Result<ProcessExit,ProcessError>:io
```

### process.terminate

```liza
process.terminate(child:process.Child)->Result<ProcessDone,ProcessError>:io
```

### process.kill

```liza
process.kill(child:process.Child)->Result<ProcessDone,ProcessError>:io
```

### process.close

```liza
process.close(child:process.Child)->Result<ProcessDone,ProcessCloseFailure>:io,alloc
```
