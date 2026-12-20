"""Alternate engine fixture only. Never install in a released browser wallet."""
from types import ModuleType, SimpleNamespace
import sys
from js import meterCompile, meterImports, meterInstantiate, meterRun, Object
from pyodide.ffi import to_js, create_proxy, JsException

class RefusedModule(RuntimeError): pass
class WTrap(Exception): pass
class FuncType:
    def __init__(self, params, results):
        self.params, self.results = params, results
class Store:
    def __init__(self, engine):
        self.instance = None
    def set_limits(self, **limits):
        if limits != dict(memory_size=4*65536, table_elements=256, instances=1, tables=1, memories=1):
            raise RefusedModule("unexpected store policy")
    def set_fuel(self, amount):
        if self.instance:
            getattr(self.instance.exports, "__fuel").value = amount
        else:
            self._fuel = amount
    def get_fuel(self):
        return max(0, int(getattr(self.instance.exports, "__fuel").value))
class Module:
    def __init__(self, engine, code):
        compiled = meterCompile(to_js(bytes(code)))
        if hasattr(compiled, "refusal"):
            raise RefusedModule(str(compiled.refusal))
        self.compiled = compiled.module
        sigs = {"read":(1,1), "write":(2,0), "emit":(3,0), "owner":(0,1), "account":(1,1)}
        typ = lambda p,r: FuncType(["i64"]*p, ["i64"]*r)
        # JS verifies these exact signatures from the binary before returning imports.
        self.import_names = list(meterImports(self.compiled).to_py())
        self.imports = [SimpleNamespace(module="sovereign", name=n, type=typ(*sigs[n])) for n in self.import_names]
        self.exports = [SimpleNamespace(name=n, type=typ(5,1)) for n in ("execute","query")]
class Linker:
    def __init__(self, engine):
        self.host = {}
    def define_func(self, module, name, typ, fn):
        if module != "sovereign":
            raise RefusedModule("unexpected host module")
        self.host[name] = fn
    def instantiate(self, store, mod):
        trap = []
        def invoke_host(fn, xs):
            try:
                return fn(*map(int, xs))
            except WTrap as exc:
                trap.append(exc)
                raise
        proxied = {n:create_proxy(lambda *xs,fn=self.host[n]:invoke_host(fn,xs)) for n in mod.import_names}
        def cleanup():
            for proxy in proxied.values():
                proxy.destroy()
        try:
            instance = meterInstantiate(mod.compiled,to_js(proxied,dict_converter=Object.fromEntries))
            store.instance = instance
            store.set_fuel(store._fuel)
        except Exception:
            cleanup()
            raise
        class Instance:
            def exports(self, store):
                def method(name):
                    def invoke(store,*args):
                        try:
                            result = meterRun(instance,name,*map(str,args))
                            if hasattr(result,"trap"):
                                raise WTrap("verified laboratory " + str(result.trap))
                            return int(result.value)
                        except JsException:
                            # Only normalize explicitly captured native callback traps here.
                            # All adapter errors and raw JS errors abort verification.
                            if trap:
                                raise trap[0] from None
                            raise
                        finally:
                            cleanup()
                    return invoke
                return {n:method(n) for n in ("execute","query")}
        return Instance()
w = ModuleType("wasmtime")
for name in ("FuncType","Store","Linker","Module"):
    setattr(w,name,globals()[name])
w.ValType = SimpleNamespace(i64=lambda:"i64")
w.Trap = WTrap
w.WasmtimeError = type("WasmtimeError",(Exception,),{})
w._ffi = None
sys.modules["wasmtime"] = w
from sovereign_compute import runtime
def fixture_engine(native=False,isolated=False,fixed_memory=False):
    if (native,isolated,fixed_memory) != (True,False,False):
        raise RefusedModule("only basic native Compute v1")
    return object()
runtime._engine = fixture_engine
