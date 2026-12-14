# Регионы и буферы

[Все разделы API](api.md) · [Подробное руководство](regions.md)

## Регион и буфер

Создайте регион заданной вместимости в байтах. Укажите тип элемента, число элементов и начальное значение в `memory.alloc<T>`. Функции `len` и `view` сохраняют владельца. Вызов `memory.set(move buffer, index, value)` возвращает обновлённый буфер. После последнего использования представлений вызовите `memory.release(move buffer)` для каждого буфера, затем `memory.close(move region)`. При ошибке выделения уже созданный регион тоже нужно закрыть.

### memory.create

```liza
memory.create(capacity:u64)->Result<memory.Region,MemoryError>:alloc
```

### memory.alloc

```liza
memory.alloc<T>(region:memory.Region,count:u32,initial:T)->Result<memory.Buffer<T>,MemoryError>:alloc
```

### memory.set

```liza
memory.set(buffer:memory.Buffer<T>,index:u32,value:T)->memory.Buffer<T>
```

### memory.view

```liza
memory.view(buffer:memory.Buffer<T>)->View<T>
```

### memory.len

```liza
memory.len(buffer:memory.Buffer<T>)->u32
```

### memory.release

```liza
memory.release(buffer:memory.Buffer<T>)->u32
```

### memory.close

```liza
memory.close(region:memory.Region)->u32:alloc
```
