import random
from datetime import date, timedelta
import db


def _week_bounds(date_str):
    d = date.fromisoformat(date_str)
    start = d - timedelta(days=d.weekday())
    return str(start), str(start + timedelta(days=6))


def _available_pool(date_str, time_slot):
    """Return teachers who are not unavailable and not assigned at this slot."""
    all_teachers = db.get_teachers()
    unavailable  = db.get_unavailable_teacher_ids(date_str, time_slot)
    already_used = db.get_assigned_teacher_ids(date_str, time_slot)
    blocked = unavailable | already_used
    return [t for t in all_teachers if t["id"] not in blocked]


def _best_for_role(pool, subject_lower, role, date_str):
    """
    Pick the best teacher from pool for the given role.
    supervisor/helper → prefer subject match.
    fiscal            → prefer lower week classroom load.
    Returns (chosen_or_None, remaining_pool).
    """
    if not pool:
        return None, pool

    if role in ("supervisor", "helper"):
        week_start, week_end = _week_bounds(date_str)
        week_counts = db.get_classroom_counts_for_week(week_start, week_end)
        chosen = min(pool, key=lambda t: (
            0 if t["subject"].strip().lower() == subject_lower else 1,
            week_counts.get(t["id"], 0),
            random.random(),
        ))
    else:  # fiscal
        week_start, week_end = _week_bounds(date_str)
        week_counts = db.get_classroom_counts_for_week(week_start, week_end)
        chosen = min(pool, key=lambda t: (week_counts.get(t["id"], 0), random.random()))

    return chosen, [t for t in pool if t["id"] != chosen["id"]]


def auto_assign(test_id, date_str, time_slot, subject):
    """
    Assign supervisor, helper, and one fiscal per classroom.

    Priority rules:
    - Supervisor / helper: prefer teachers whose subject matches the test subject.
    - Fiscais: prefer teachers with fewer classroom assignments this week,
      then random as tiebreaker.
    - No teacher is assigned to two roles at the same time slot.
    - No teacher fiscalizes the same classroom twice on the same day.
    """
    unavailable  = db.get_unavailable_teacher_ids(date_str, time_slot)
    already_used = db.get_assigned_teacher_ids(date_str, time_slot, exclude_test_id=test_id)
    blocked      = unavailable | already_used
    available    = [t for t in db.get_teachers() if t["id"] not in blocked]

    subject_lower = subject.strip().lower()

    # ── Supervisor and helper ─────────────────────────────────────────────────
    supervisor, available = _best_for_role(available, subject_lower, "supervisor", date_str)
    helper,     available = _best_for_role(available, subject_lower, "helper",     date_str)

    supervisor_id = supervisor["id"] if supervisor else None
    helper_id     = helper["id"]     if helper     else None
    db.set_assignment(test_id, supervisor_id, helper_id)

    # ── Fiscais: sort remaining pool by week classroom load ───────────────────
    week_start, week_end = _week_bounds(date_str)
    week_counts = db.get_classroom_counts_for_week(week_start, week_end)

    for classroom in db.get_classrooms():
        room_blocked = (db.get_unavailable_teacher_ids_for_classroom(classroom["id"])
                        | db.get_teacher_ids_in_classroom_on_date(date_str, classroom["id"], exclude_test_id=test_id))
        room_pool = [t for t in available if t["id"] not in room_blocked]
        room_pool.sort(key=lambda t: (week_counts.get(t["id"], 0), random.random()))
        if room_pool:
            fiscal    = room_pool[0]
            fiscal_id = fiscal["id"]
            available.remove(fiscal)
            week_counts[fiscal_id] = week_counts.get(fiscal_id, 0) + 1
        else:
            fiscal_id = None
        db.set_classroom_teacher(test_id, classroom["id"], fiscal_id)

    return supervisor_id, helper_id


def reassign_empty_slots(date_str, time_slot):
    """
    Fill any NULL supervisor/helper/fiscal roles in all tests at this slot.
    Used after a teacher is deleted and their slots are NULLed by the DB layer.
    """
    tests = db.get_tests_for_cell(date_str, time_slot)
    for test in tests:
        test_id       = test["id"]
        subject_lower = test["subject"].strip().lower()

        if test.get("supervisor_id") is None:
            pool = _available_pool(date_str, time_slot)
            replacement, _ = _best_for_role(pool, subject_lower, "supervisor", date_str)
            db.update_supervisor(test_id, replacement["id"] if replacement else None)

        if test.get("helper_id") is None:
            pool = _available_pool(date_str, time_slot)
            replacement, _ = _best_for_role(pool, subject_lower, "helper", date_str)
            db.update_helper(test_id, replacement["id"] if replacement else None)

        for ct in test.get("classroom_teachers", []):
            if ct.get("teacher_id") is None:
                pool = _available_pool(date_str, time_slot)
                room_blocked = (db.get_unavailable_teacher_ids_for_classroom(ct["classroom_id"])
                                | db.get_teacher_ids_in_classroom_on_date(date_str, ct["classroom_id"], exclude_test_id=test_id))
                pool = [t for t in pool if t["id"] not in room_blocked]
                replacement, _ = _best_for_role(pool, subject_lower, "fiscal", date_str)
                db.set_classroom_teacher(
                    test_id, ct["classroom_id"],
                    replacement["id"] if replacement else None,
                )


def reassign_after_unavailability(teacher_id, date_str, time_slot):
    """
    Called when a teacher is marked unavailable for a slot they were already
    assigned to. Clears each of their roles in that slot and replaces them
    following the same priority rules.
    """
    tests = db.get_tests_for_cell(date_str, time_slot)

    for test in tests:
        test_id       = test["id"]
        subject_lower = test["subject"].strip().lower()

        # ── Supervisor ────────────────────────────────────────────────────────
        if test.get("supervisor_id") == teacher_id:
            db.update_supervisor(test_id, None)
            pool = _available_pool(date_str, time_slot)
            replacement, _ = _best_for_role(pool, subject_lower, "supervisor", date_str)
            db.update_supervisor(test_id, replacement["id"] if replacement else None)

        # ── Helper ────────────────────────────────────────────────────────────
        if test.get("helper_id") == teacher_id:
            db.update_helper(test_id, None)
            pool = _available_pool(date_str, time_slot)
            replacement, _ = _best_for_role(pool, subject_lower, "helper", date_str)
            db.update_helper(test_id, replacement["id"] if replacement else None)

        # ── Classroom fiscais ─────────────────────────────────────────────────
        for ct in test.get("classroom_teachers", []):
            if ct.get("teacher_id") == teacher_id:
                db.set_classroom_teacher(test_id, ct["classroom_id"], None)
                pool = _available_pool(date_str, time_slot)
                room_blocked = (db.get_unavailable_teacher_ids_for_classroom(ct["classroom_id"])
                                | db.get_teacher_ids_in_classroom_on_date(date_str, ct["classroom_id"], exclude_test_id=test_id))
                pool = [t for t in pool if t["id"] not in room_blocked]
                replacement, _ = _best_for_role(pool, subject_lower, "fiscal", date_str)
                db.set_classroom_teacher(
                    test_id, ct["classroom_id"],
                    replacement["id"] if replacement else None,
                )
