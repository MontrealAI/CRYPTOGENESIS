// Optional CPython 3.12 TEST worker helpers. Only the common printable ASCII
// subset is encoded here. All other inputs fall back to the installed codec.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>
#include <limits.h>

typedef struct {
    PyObject *bytes;
    Py_ssize_t used, capacity, limit;
    int items;
} Buffer;

// Never allocate from a declared length. Grow against the caller's real bound.
static int append(Buffer *b, const char *str, Py_ssize_t len) {
    if (len < 0 || len > b->limit - b->used) return 0;
    Py_ssize_t target = b->used + len;
    if (target > b->capacity) {
        Py_ssize_t cap = b->capacity > b->limit/2 ? b->limit : b->capacity * 2;
        if (cap < target) cap = target;
        if (PyByteArray_Resize(b->bytes, cap) < 0) return 0;
        b->capacity = cap;
    }
    memcpy(PyByteArray_AS_STRING(b->bytes) + b->used, str, (size_t)len);
    b->used = target;
    return 1;
}

static int string(Buffer *b, PyObject *v) {
    if (!PyUnicode_CheckExact(v) || !PyUnicode_IS_ASCII(v)) return 0;
    Py_ssize_t len = PyUnicode_GET_LENGTH(v);
    if (len > 262144) return 0;
    const unsigned char *data = PyUnicode_1BYTE_DATA(v);
    unsigned invalid = 0;
    for (Py_ssize_t i = 0; i < len; ++i) {
        unsigned ch = data[i];
        invalid |= (ch < 32) | (ch == 127) | (ch == '"') | (ch == '\\');
    }
    return !invalid && append(b,"\"",1) && append(b,(const char *)data,len) && append(b,"\"",1);
}

static int encode(Buffer *b, PyObject *v, int depth) {
    if (++b->items > 20000 || depth > 24) return 0;
    if (v == Py_None) return append(b,"null",4);
    if (v == Py_True) return append(b,"true",4);
    if (v == Py_False) return append(b,"false",5);
    if (PyLong_CheckExact(v)) {
        int overflow = 0;
        long long number = PyLong_AsLongLongAndOverflow(v, &overflow);
        if (overflow || number == LLONG_MIN || PyErr_Occurred()) return 0;
        PyObject *s = PyObject_Str(v);
        if (!s) return 0;
        int ok = append(b,(const char *)PyUnicode_1BYTE_DATA(s),PyUnicode_GET_LENGTH(s));
        Py_DECREF(s);
        return ok;
    }
    if (PyUnicode_CheckExact(v)) return string(b,v);
    if (PyList_CheckExact(v)) {
        if (PyList_GET_SIZE(v) > 20000 - b->items || !append(b,"[",1)) return 0;
        for (Py_ssize_t i = 0; i < PyList_GET_SIZE(v); ++i) {
            if ((i && !append(b,",",1)) || !encode(b,PyList_GET_ITEM(v,i),depth+1)) return 0;
        }
        return append(b,"]",1);
    }
    if (!PyDict_CheckExact(v) || PyDict_Size(v) > (20000 - b->items)/2) return 0;
    PyObject *keys = PyDict_Keys(v);
    if (!keys) return 0;
    int ok = 0;
    for (Py_ssize_t i=0; i<PyList_GET_SIZE(keys); ++i) {
        if (!PyUnicode_CheckExact(PyList_GET_ITEM(keys,i))) goto done;
    }
    if (PyList_Sort(keys) < 0 || !append(b,"{",1)) goto done;
    for (Py_ssize_t i=0; i<PyList_GET_SIZE(keys); ++i) {
        PyObject *k = PyList_GET_ITEM(keys,i);
        PyObject *value = PyDict_GetItemWithError(v,k);
        if (!value || depth==24 || ++b->items > 20000 || (i && !append(b,",",1)) ||
            !string(b,k) || !append(b,":",1) || !encode(b,value,depth+1)) goto done;
    }
    ok = append(b,"}",1);
done:
    Py_DECREF(keys);
    return ok;
}

static PyObject *wire(PyObject *self, PyObject *args) {
    PyObject *v;
    Py_ssize_t limit;
    if (!PyArg_ParseTuple(args,"On",&v,&limit)) return NULL;
    if (limit <= 0) Py_RETURN_NOTIMPLEMENTED;
    Buffer b = {PyByteArray_FromStringAndSize(NULL,0),0,0,limit,0};
    if (!b.bytes) return NULL;
    PyObject *out = NULL;
    if (encode(&b,v,0)) out = PyBytes_FromStringAndSize(PyByteArray_AS_STRING(b.bytes),b.used);
    else if (!PyErr_Occurred()) out = Py_NewRef(Py_NotImplemented);
    Py_DECREF(b.bytes);
    return out;
}

// Copy only plain containers and immutable scalar leaves. Preserve aliasing
// with the same identity memo used by deepcopy. No reference crosses calls.
static PyObject *duplicate(PyObject *v, PyObject *memo, int depth) {
    if (v==Py_None || PyBool_Check(v) || PyLong_CheckExact(v) || PyUnicode_CheckExact(v))
        return Py_NewRef(v);
    if (depth>32 || (!PyList_CheckExact(v) && !PyDict_CheckExact(v))) return NULL;
    PyObject *id = PyLong_FromVoidPtr(v);
    if (!id) return NULL;
    PyObject *seen = PyDict_GetItemWithError(memo,id);
    if (seen || PyErr_Occurred()) {
        Py_DECREF(id);
        return Py_XNewRef(seen);
    }
    PyObject *out = PyList_CheckExact(v) ? PyList_New(0) : PyDict_New();
    if (!out || PyDict_SetItem(memo,id,out)<0) {
        Py_DECREF(id);
        Py_XDECREF(out);
        return NULL;
    }
    Py_DECREF(id);
    if (PyList_CheckExact(v)) {
        for (Py_ssize_t i=0;i<PyList_GET_SIZE(v);++i) {
            PyObject *item = duplicate(PyList_GET_ITEM(v,i),memo,depth+1);
            if (!item) goto fail;
            int status = PyList_Append(out,item);
            Py_DECREF(item);
            if (status<0) goto fail;
        }
    } else {
        Py_ssize_t pos=0;
        PyObject *k, *value;
        while (PyDict_Next(v,&pos,&k,&value)) {
            if (!PyUnicode_CheckExact(k)) goto fail;
            PyObject *item = duplicate(value,memo,depth+1);
            if (!item) goto fail;
            int status = PyDict_SetItem(out,k,item);
            Py_DECREF(item);
            if (status<0) goto fail;
        }
    }
    return out;
fail:
    Py_DECREF(out);
    return NULL;
}

static PyObject *json_clone(PyObject *self, PyObject *value) {
    PyObject *memo=PyDict_New();
    if (!memo) return NULL;
    PyObject *out=duplicate(value,memo,0);
    Py_DECREF(memo);
    if (!out && !PyErr_Occurred()) Py_RETURN_NOTIMPLEMENTED;
    return out;
}

static PyMethodDef methods[] = {
    {"wire",wire,METH_VARARGS,NULL},
    {"clone",json_clone,METH_O,NULL},
    {NULL,NULL,0,NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_public_json", NULL, -1, methods, NULL, NULL, NULL, NULL
};
PyMODINIT_FUNC PyInit__public_json(void) { return PyModule_Create(&module); }
