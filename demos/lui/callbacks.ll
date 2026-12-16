; macOS C entry points. Model storage is zero-initialized, naturally aligned
; and owned by one window. Each callback borrows it only for the call.
define i64 @lui_model_size() {
  ret i64 ptrtoint (ptr getelementptr (%struct.lui.Model, ptr null, i32 1) to i64)
}
define void @lui_model_init(ptr %m, i32 %w, i32 %h) {
  call i32 @liza_lui.initialize(ptr %m, i32 %w, i32 %h)
  ret void
}
define i32 @lui_model_store(ptr %m, i32 %kind, i32 %id, i32 %x, i32 %y, i32 %w, i32 %h, ptr %p, i32 %n) {
  %base = insertvalue {ptr, i32} zeroinitializer, ptr %p, 0
  %text = insertvalue {ptr, i32} %base, i32 %n, 1
  %r = call i32 @liza_lui.store(ptr %m, i32 %kind, i32 %id, i32 %x, i32 %y, i32 %w, i32 %h, {ptr, i32} %text)
  ret i32 %r
}
define i32 @lui_model_pointer(ptr %m, i32 %action, i32 %x, i32 %y) {
  %r = call i32 @liza_lui.pointer(ptr %m, i32 %action, i32 %x, i32 %y)
  ret i32 %r
}
define i32 @lui_model_paint(ptr %m, ptr %graphic) {
  %r = call i32 @liza_lui.paint(ptr %m, ptr %graphic)
  ret i32 %r
}
define i32 @lui_model_read(ptr %m, i32 %id, ptr %out) {
  %r = call i32 @liza_lui.read(ptr %m, i32 %id, ptr %out)
  ret i32 %r
}
define i32 @lui_model_key(ptr %m, i32 %action, i32 %shift, ptr %p, i32 %n) {
  %base = insertvalue {ptr, i32} zeroinitializer, ptr %p, 0
  %text = insertvalue {ptr, i32} %base, i32 %n, 1
  %r = call i32 @liza_lui.key(ptr %m, i32 %action, i32 %shift, {ptr, i32} %text)
  ret i32 %r
}
define i32 @lui_model_resize(ptr %m, i32 %w, i32 %h) {
  %r = call i32 @liza_lui.resize(ptr %m, i32 %w, i32 %h)
  ret i32 %r
}
define i32 @lui_model_place(ptr %m, i32 %kind, i32 %id, i32 %parent, i32 %w, i32 %h, i32 %pad, i32 %gap, i32 %align, ptr %p, i32 %n) {
  %base = insertvalue {ptr, i32} zeroinitializer, ptr %p, 0
  %text = insertvalue {ptr, i32} %base, i32 %n, 1
  %r = call i32 @liza_lui.place(ptr %m, i32 %kind, i32 %id, i32 %parent, i32 %w, i32 %h, i32 %pad, i32 %gap, i32 %align, {ptr, i32} %text)
  ret i32 %r
}
define i32 @lui_model_choice(ptr %m, i32 %id, i32 %parent, i32 %x, i32 %y, i32 %w, i32 %h, i32 %group, i32 %checked, ptr %p, i32 %n) {
  %base = insertvalue {ptr, i32} zeroinitializer, ptr %p, 0
  %text = insertvalue {ptr, i32} %base, i32 %n, 1
  %r = call i32 @liza_lui.choice(ptr %m, i32 %id, i32 %parent, i32 %x, i32 %y, i32 %w, i32 %h, i32 %group, i32 %checked, {ptr, i32} %text)
  ret i32 %r
}
define i32 @lui_model_state(ptr %m, i32 %id, i32 %op) {
  %r = call i32 @liza_lui.state(ptr %m, i32 %id, i32 %op)
  ret i32 %r
}
define i32 @lui_model_add_list(ptr %m, i32 %id, i32 %parent, i32 %x, i32 %y, i32 %w, i32 %h, i32 %count, i32 %combo) {
  %r = call i32 @liza_lui.add_list(ptr %m, i32 %id, i32 %parent, i32 %x, i32 %y, i32 %w, i32 %h, i32 %count, i32 %combo)
  ret i32 %r
}
define i32 @lui_model_list_op(ptr %m, i32 %id, i32 %op, i32 %value, ptr %p, i32 %n) {
  %base = insertvalue {ptr, i32} zeroinitializer, ptr %p, 0
  %text = insertvalue {ptr, i32} %base, i32 %n, 1
  %r = call i32 @liza_lui.list_op(ptr %m, i32 %id, i32 %op, i32 %value, {ptr, i32} %text)
  ret i32 %r
}
define i32 @lui_model_request(ptr %m, ptr %rows) {
  %r = call i32 @liza_lui.request(ptr %m, ptr %rows)
  ret i32 %r
}
define i32 @lui_model_wheel(ptr %m, i32 %x, i32 %y, i32 %up, i32 %steps) {
  %r = call i32 @liza_lui.wheel(ptr %m, i32 %x, i32 %y, i32 %up, i32 %steps)
  ret i32 %r
}
