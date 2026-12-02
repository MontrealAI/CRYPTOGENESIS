(module
  (import "sovereign" "read" (func $read (param i64) (result i64)))
  (import "sovereign" "write" (func $write (param i64 i64)))
  (import "sovereign" "owner" (func $issuer (result i64)))
  (import "sovereign" "account" (func $account (param i64) (result i64)))
  (import "sovereign" "emit" (func $emit (param i64 i64 i64)))

  ;; Slot 1 holds the current owner after the first transfer. Slot 2 is the
  ;; ownership revision. Slot 3 is the pending recipient and slot 4 is retired.
  ;; Slot 5 holds the conservative nonexclusive ceiling. Slot 6 is the holder
  ;; of the current or most recent exclusive operating licence.
  ;; Each account has four words at 32 + account * 4: offer, offer revision,
  ;; accepted terms, operation sequence. Terms encode expiry * 64 + flags.

  (func $require (param $condition i32)
    local.get $condition i32.eqz if unreachable end)
  (func $owner (result i64)
    i64.const 1 call $read
    i64.eqz if (result i64) call $issuer else i64.const 1 call $read end)
  (func $revision (result i64)
    i64.const 2 call $read i64.const 1 i64.add)
  (func $base (param $who i64) (result i64)
    local.get $who call $account i64.eqz i32.eqz call $require
    local.get $who i64.const 4 i64.mul i64.const 32 i64.add)
  (func $accepted (param $who i64) (result i64)
    local.get $who call $base i64.const 2 i64.add call $read)
  (func $until (param $terms i64) (result i64)
    local.get $terms i64.const 6 i64.shr_u)
  (func $current-exclusive (param $height i64) (result i64)
    (local $holder i64)
    i64.const 6 call $read local.tee $holder
    i64.eqz if (result i64) i64.const 0 else
      local.get $holder call $accepted call $until local.get $height i64.gt_u
      if (result i64) local.get $holder else i64.const 0 end
    end)

  (func (export "execute") (param $caller i64) (param $op i64) (param $a i64) (param $b i64)
        (param $height i64) (result i64)
    (local $key i64) (local $until i64) (local $exclusive i64) (local $terms i64)
    i64.const 4 call $read i64.eqz call $require
    local.get $caller call $account i64.eqz i32.eqz call $require
    local.get $height call $current-exclusive local.set $exclusive

    local.get $op i64.const 1 i64.eq if
      local.get $caller call $owner i64.eq call $require
      local.get $b call $revision i64.eq call $require
      local.get $a i64.eqz i32.eqz if
        local.get $a call $account i64.eqz i32.eqz call $require
        local.get $a local.get $caller i64.ne call $require
      end
      i64.const 3 local.get $a call $write
    else local.get $op i64.const 2 i64.eq if
      local.get $caller i64.const 3 call $read i64.eq call $require
      local.get $a call $revision i64.eq call $require
      local.get $b call $owner i64.eq call $require
      local.get $a i64.const 9223372036854775807 i64.lt_u call $require
      i64.const 1 local.get $caller call $write
      i64.const 2 local.get $a call $write
      i64.const 3 i64.const 0 call $write
    else local.get $op i64.const 3 i64.eq if
      local.get $caller call $owner i64.eq call $require
      local.get $a local.get $caller i64.ne call $require
      local.get $a call $base local.set $key
      local.get $b i64.eqz i32.eqz if
        local.get $b i64.const 0 i64.gt_s call $require
        local.get $b i64.const 15 i64.and i64.eqz i32.eqz call $require
        local.get $b call $until local.get $height i64.gt_u call $require
        local.get $b i64.const 16 i64.and i64.eqz i32.eqz if
          local.get $b i64.const 15 i64.and i64.const 1 i64.eq call $require
        end
      end
      local.get $key local.get $b call $write
      local.get $key i64.const 1 i64.add call $revision call $write
    else local.get $op i64.const 4 i64.eq if
      local.get $caller call $owner i64.ne call $require
      local.get $caller call $base local.set $key
      local.get $b call $revision i64.eq call $require
      local.get $key i64.const 1 i64.add call $read local.get $b i64.eq call $require
      local.get $key call $read local.tee $terms local.get $a i64.eq call $require
      local.get $terms call $until local.tee $until local.get $height i64.gt_u call $require
      local.get $caller call $accepted call $until local.get $height i64.le_u call $require
      local.get $exclusive i64.eqz call $require
      local.get $terms i64.const 16 i64.and i64.eqz if
        local.get $until i64.const 5 call $read i64.gt_u if
          i64.const 5 local.get $until call $write
        end
      else
        i64.const 5 call $read local.get $height i64.le_u call $require
        i64.const 6 local.get $caller call $write
      end
      local.get $key i64.const 2 i64.add local.get $terms call $write
      local.get $key i64.const 0 call $write
      local.get $key i64.const 1 i64.add i64.const 0 call $write
    else local.get $op i64.const 5 i64.eq if
      local.get $caller call $owner i64.eq call $require
      local.get $a call $accepted local.tee $terms local.get $b i64.eq call $require
      local.get $terms i64.const 32 i64.and i64.eqz i32.eqz call $require
      local.get $a call $base i64.const 2 i64.add i64.const 0 call $write
      local.get $a i64.const 6 call $read i64.eq if i64.const 6 i64.const 0 call $write end
    else local.get $op i64.const 6 i64.eq if
      local.get $b i64.const 0 i64.gt_s call $require
      local.get $exclusive i64.eqz if
        local.get $caller call $owner i64.ne if
          local.get $caller call $accepted local.tee $terms call $until local.get $height i64.gt_u call $require
          local.get $terms i64.const 1 i64.and i64.const 1 i64.eq call $require
        end
      else local.get $exclusive local.get $caller i64.eq call $require end
      local.get $caller call $base i64.const 3 i64.add local.set $key
      local.get $a i64.const 0 i64.gt_s call $require
      local.get $key call $read local.get $a i64.const 1 i64.sub i64.eq call $require
      local.get $key local.get $a call $write
      i64.const 8 local.get $a local.get $b call $emit
    else local.get $op i64.const 7 i64.eq if
      local.get $caller call $owner i64.eq call $require
      local.get $a call $revision i64.eq call $require
      local.get $b i64.eqz call $require
      local.get $exclusive i64.eqz call $require
      i64.const 5 call $read local.get $height i64.le_u call $require
      i64.const 4 i64.const 1 call $write
    else unreachable end end end end end end end
    local.get $op local.get $caller local.get $a call $emit
    i64.const 1)

  ;; The SDK reads authenticated words directly. The required query export
  ;; also exposes each stored word without modifying contract state.
  (func (export "query") (param i64 i64 i64 i64 i64) (result i64)
    local.get 2 call $read))
