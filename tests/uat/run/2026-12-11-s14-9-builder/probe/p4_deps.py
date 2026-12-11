# Which sensor_parameters properties core_fins and seat_plug read (expressions in their
# OutListRecursive). exec() inside script_exec; sets result.
import re


def _params(name):
    obj = doc.getObject(name)  # noqa: F821 - script_exec global
    found = set()
    for item in [obj] + list(obj.OutListRecursive):
        for _prop, text in item.ExpressionEngine:
            found.update(re.findall(r"sensor_parameters\.(\w+)", text))
    return found


fins = _params("core_fins")
plug = _params("seat_plug")
result = {"fins_only": sorted(fins - plug), "both": sorted(fins & plug), "plug_only": sorted(plug - fins)}
