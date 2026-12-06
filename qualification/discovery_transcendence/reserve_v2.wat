(module
  (import "sovereign" "read" (func $read (param i64) (result i64)))
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) unreachable)
  (func (export "query") (param i64 i64) (param $cash i64) (param i64 i64) (result i64)
    (local $count i64) (local $periods i64) (local $position i64)
    (local.set $periods (call $read (i64.const 0)))
    (if (i64.ne (i64.and (local.get $periods) (i64.const 1)) (i64.const 0)) (then unreachable))
    (local.set $periods (i64.shr_u (local.get $periods) (i64.const 1)))
    (block $stop
      (loop $period
        (br_if $stop (i64.eq (local.get $periods) (local.get $count)))
        (local.set $position (i64.shl (local.get $count) (i64.const 1)))
        (local.set $cash
          (i64.add (local.get $cash) (call $read (i64.add (local.get $position) (i64.const 1)))))
        (if (i64.lt_s (local.get $cash) (i64.const 0)) (then unreachable))
        (local.set $cash
          (i64.sub (local.get $cash) (call $read (i64.add (local.get $position) (i64.const 2)))))
        (br_if $stop (i64.lt_s (local.get $cash) (i64.const 0)))
        (local.set $count (i64.add (local.get $count) (i64.const 1)))
        (br $period)))
    (local.get $count)))
