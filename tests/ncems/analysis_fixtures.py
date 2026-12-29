"""Synthetic, non-scientific embedding fixtures. Never real run outputs."""
import math


def records():
    rows = []
    for encoder in ("biolinkbert", "specter2"):
        for origin in ("human", "ai"):
            conditions = (None,) if origin == "human" else ("G-independent", "G-sequential-different", "G-persona")
            for condition in conditions:
                for slot in range(1, 5):
                    uid = "fixture:h:" + str(slot) if origin == "human" else "fixture:" + condition + ":" + str(slot)
                    for component in ("whole", "methods", "datasets"):
                        angle = slot * (.65 if origin == "human" else .15) + (.1 if component == "methods" else 0)
                        absent = component == "datasets" and slot == 4
                        rows.append({"fixture_only": True, "sample_uid": uid, "task": "proposals", "origin": origin,
                                     "model": "gpt-5.6-sol" if origin == "ai" else None, "condition": condition, "replicate": 1,
                                     "encoder_key": encoder, "representation": "scientific_abstract_v1" if component == "whole" else "extracted_provisional",
                                     "component": component, "stance": "whole", "slot": slot,
                                     "presence_state": "absent" if absent else "present",
                                     "vector": None if absent else [math.cos(angle), math.sin(angle)]})
            conditions = (None,) if origin == "human" else ("R-independent", "R-focus-diverse", "R-persona")
            for condition in conditions:
                for target, size in (("fixture:h:1", 2), ("fixture:h:2", 3)):
                    for slot in range(1, size + 1):
                        uid = "fixture:review:" + str(condition) + ":" + target + ":" + str(slot)
                        for stance in ("whole", "strength", "weakness"):
                            angle = slot * (.6 if origin == "human" else .2) + (.1 if stance == "weakness" else 0)
                            rows.append({"fixture_only": True, "sample_uid": uid, "target_uid": target, "task": "reviews", "origin": origin,
                                         "model": "gpt-5.6-sol" if origin == "ai" else None, "condition": condition, "replicate": 1,
                                         "encoder_key": encoder, "representation": "appraisal_provisional", "component": "whole", "stance": stance,
                                         "slot": slot, "presence_state": "present", "vector": [math.cos(angle), math.sin(angle)]})
    return rows
