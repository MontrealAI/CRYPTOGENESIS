(module
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) unreachable)
  (func (export "query") (param i64 i64) (param $funded i64) (param $minimum i64) (param i64) (result i64)
    (i64.extend_i32_u (i64.ge_u (local.get $funded) (local.get $minimum)))))
