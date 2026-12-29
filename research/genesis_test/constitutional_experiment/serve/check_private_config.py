"""Consume the resolved Compose model from --profile client config --format json."""
import json
import sys


def require(condition, label):
    if not condition:
        raise SystemExit("Refusing private TEST configuration: " + label)


def check(model):
    nodes = ("node1", "node2", "node3", "node4")
    seats = model["services"]
    require(set(seats) == {*nodes, "wallet"}, "unexpected services")
    require(set(model["networks"]) == {"private"} and
            model["networks"]["private"].get("internal") is True, "network")
    expected = set()
    for role, service in seats.items():
        wallet = role == "wallet"
        module = "newnet.client" if wallet else "newnet.operate"
        require(service["entrypoint"] == ["/opt/runtime/bin/python3", "-B", "-s", "-m", module],
                role + " entrypoint")
        require(not service.get("ports") and not service.get("network_mode") and
                not service.get("privileged") and not service.get("volumes_from")
                and set(service["networks"]) == {"private"}, role + " isolation")
        require(service["user"] == "10001:10001" and service.get("read_only") is True
                and "ALL" in service["cap_drop"], role + " runtime user")
        if wallet:
            mounts = {"/config": "walletconfig", "/wallet": "walletdata", "/wrapping": "walletwrapping"}
            require(service.get("profiles") == ["client"], "opt-in client")
        else:
            n = role[-1]
            mounts = {"/config": "serverconfig" if role == "node1" else "ownerconfig",
                      "/var/lib/sovereign": "seat" + n, "/var/lib/wrapping": "wrapping" + n,
                      "/exchange": "public" + n}
            require(service["command"] == ["--seat", role, "--data", "/var/lib/sovereign",
                                             "--wrapping", "/var/lib/wrapping"], role + " arguments")
        for v in service["volumes"]:
            target = v["target"]
            require(v["type"] == "volume" and v["source"] == mounts.pop(target, None)
                    and v.get("read_only", False) is (target == "/config"), role + " mount")
            expected.add(v["source"])
        require(not mounts, role + " missing mounts")
    require(set(model["volumes"]) == expected, "unexpected volume")
    for name, spec in model["volumes"].items():
        require(spec["name"] == model["name"] + "_" + name and not spec.get("external")
                and not spec.get("driver_opts"), "volume outside project")
    print("Private TEST configuration verified for four validators and the separate wallet")


if __name__ == "__main__":
    check(json.load(sys.stdin))
