/* Linux validator entry point. CPython opens the ZIP appended to this ELF. */
#include <Python.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    char **args = calloc((size_t)argc + 4, sizeof(*args));
    if (args == NULL)
        return 1;
    args[0] = argv[0];
    args[1] = "-I";
    args[2] = "-B";
    args[3] = "/proc/self/exe";
    for (int index = 1; index < argc; ++index)
        args[index + 3] = argv[index];
    int status = Py_BytesMain(argc + 3, args);
    free(args);
    return status;
}
