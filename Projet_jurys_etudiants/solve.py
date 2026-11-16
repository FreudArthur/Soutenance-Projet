"""Glouton A/R1 : construction d'un planning avec retour arriere borne."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

MAX_SAFE_INTEGER = 9007199254740991


@dataclass(frozen=True, order=True)
class TimeSlot:
    day: int
    slot: int


@dataclass(frozen=True)
class Teacher:
    id: str
    can_preside: bool
    can_examine: bool
    domains: frozenset[str]
    availability: frozenset[TimeSlot]
    max_sessions_per_day: int


@dataclass(frozen=True)
class Student:
    id: str
    supervisor_id: str
    domain: str
    eligible_final: bool
    availability: frozenset[TimeSlot]


@dataclass(frozen=True)
class Room:
    id: str
    availability: frozenset[TimeSlot]
    max_sessions_per_day: int


@dataclass(frozen=True)
class Instance:
    id: str
    day_count: int
    slot_count: int
    predefence_days: tuple[int, ...]
    final_defence_days: tuple[int, ...]
    teachers: tuple[Teacher, ...]
    students: tuple[Student, ...]
    rooms: tuple[Room, ...]


@dataclass(frozen=True)
class Session:
    student_id: str
    phase: str
    time: TimeSlot
    room_id: str | None
    president_id: str
    examiner_id: str

    def to_json(self) -> dict[str, object]:
        return {
            "student_id": self.student_id,
            "phase": self.phase,
            "day": self.time.day,
            "slot": self.time.slot,
            "room_id": self.room_id,
            "president_id": self.president_id,
            "examiner_id": self.examiner_id,
        }


@dataclass(frozen=True)
class StudentPlan:
    president_id: str
    examiner_id: str
    predefence: Session
    final: Session | None


def _require_int(value: object, field: str, minimum: int = 0) -> int:
    if (
        type(value) is not int
        or value < minimum
        or value > MAX_SAFE_INTEGER
    ):
        raise ValueError(
            f"{field} doit etre un entier entre {minimum} et {MAX_SAFE_INTEGER}."
        )
    return value


def _require_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} doit etre une chaine non vide.")
    return value


def _require_object(
    value: object, required_fields: set[str], field: str
) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != required_fields:
        raise ValueError(f"{field} doit contenir exactement : {', '.join(sorted(required_fields))}.")
    return value


def _unique_ids(items: list[object], field: str, label: str) -> None:
    values = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"{label}[{index}] doit etre un objet.")
        values.append(_require_text(item.get(field), f"{label}[{index}].{field}"))
    if len(values) != len(set(values)):
        raise ValueError(f"Les {label} doivent avoir des identifiants uniques.")


def _availability(
    values: object, field: str, day_count: int, slot_count: int
) -> frozenset[TimeSlot]:
    if not isinstance(values, list):
        raise ValueError(f"{field} doit etre une liste de disponibilites.")
    result: set[TimeSlot] = set()
    seen_days: set[int] = set()
    for index, item in enumerate(values):
        item = _require_object(item, {"day", "slots"}, f"{field}[{index}]")
        day = _require_int(item["day"], f"{field}[{index}].day")
        if day >= day_count or day in seen_days:
            raise ValueError(f"{field}[{index}].day est hors limites ou duplique.")
        seen_days.add(day)
        slots = item["slots"]
        if not isinstance(slots, list) or not slots:
            raise ValueError(f"{field}[{index}].slots doit etre une liste non vide.")
        for slot_index, value in enumerate(slots):
            slot = _require_int(value, f"{field}[{index}].slots[{slot_index}]")
            if slot >= slot_count:
                raise ValueError(f"{field}[{index}].slots[{slot_index}] est hors limites.")
            if TimeSlot(day, slot) in result:
                raise ValueError(f"{field}[{index}].slots contient un doublon.")
            result.add(TimeSlot(day, slot))
    return frozenset(result)


def _day_list(value: object, field: str, day_count: int) -> tuple[int, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{field} doit etre une liste non vide.")
    result = tuple(_require_int(day, f"{field}[]") for day in value)
    if len(result) != len(set(result)):
        raise ValueError(f"{field} contient un jour en double.")
    if any(day >= day_count for day in result):
        raise ValueError(f"{field} contient un jour hors de l'horizon.")
    return result


def load_instance(path: Path) -> Instance:
    """Lit les instances officielles du schema 4.0."""

    def reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Cle JSON dupliquee : {key}")
            result[key] = value
        return result

    def reject_float(value: str) -> object:
        raise ValueError(f"Les nombres JSON doivent etre des entiers : {value}")

    def reject_constant(value: str) -> object:
        raise ValueError(f"Constante JSON interdite : {value}")

    data = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=reject_duplicate_keys,
        parse_float=reject_float,
        parse_constant=reject_constant,
    )
    top_level = {
        "schema_version",
        "instance_id",
        "size",
        "seed",
        "days",
        "slots_per_day",
        "predefence_days",
        "final_defence_days",
        "domains",
        "teachers",
        "rooms",
        "students",
    }
    data = _require_object(data, top_level, "instance")
    if data["schema_version"] != "4.0":
        raise ValueError("schema_version doit valoir '4.0'.")
    if data["size"] not in ("demo", "small", "medium", "large"):
        raise ValueError("size doit valoir demo, small, medium ou large.")
    _require_int(data["seed"], "seed")
    day_count = _require_int(data["days"], "days", 1)
    slot_count = _require_int(data["slots_per_day"], "slots_per_day", 1)
    pre_days = _day_list(data["predefence_days"], "predefence_days", day_count)
    final_days = _day_list(data["final_defence_days"], "final_defence_days", day_count)
    if set(pre_days) & set(final_days):
        raise ValueError("Les periodes de pre-soutenance et de finale doivent etre disjointes.")
    if max(pre_days) >= min(final_days):
        raise ValueError("Tous les jours de pre-soutenance doivent preceder les finales.")

    raw_domains = data["domains"]
    if not isinstance(raw_domains, list) or not raw_domains:
        raise ValueError("domains doit etre une liste non vide.")
    domains = [_require_text(domain, "domains[]") for domain in raw_domains]
    if len(domains) != len(set(domains)):
        raise ValueError("domains contient un doublon.")

    raw_teachers = data["teachers"]
    raw_students = data["students"]
    raw_rooms = data["rooms"]
    if not isinstance(raw_teachers, list) or not raw_teachers:
        raise ValueError("teachers doit etre une liste non vide.")
    if not isinstance(raw_students, list) or not raw_students:
        raise ValueError("students doit etre une liste non vide.")
    if not isinstance(raw_rooms, list) or not raw_rooms:
        raise ValueError("rooms doit etre une liste non vide.")
    _unique_ids(raw_teachers, "id", "teachers")
    _unique_ids(raw_students, "id", "students")
    _unique_ids(raw_rooms, "id", "rooms")

    teachers: list[Teacher] = []
    for index, item in enumerate(raw_teachers):
        field = f"teachers[{index}]"
        item = _require_object(
            item,
            {"id", "domains", "eligible_roles", "max_sessions_per_day", "availability"},
            field,
        )
        teacher_domains = item["domains"]
        roles = item["eligible_roles"]
        if not isinstance(teacher_domains, list) or not teacher_domains:
            raise ValueError(f"{field}.domains doit etre une liste non vide.")
        teacher_domains = [
            _require_text(domain, f"{field}.domains[]") for domain in teacher_domains
        ]
        if len(teacher_domains) != len(set(teacher_domains)):
            raise ValueError(f"{field}.domains contient un doublon.")
        if any(domain not in domains for domain in teacher_domains):
            raise ValueError(f"{field}.domains reference un domaine inconnu.")
        if not isinstance(roles, list):
            raise ValueError(f"{field}.eligible_roles doit etre une liste.")
        if any(
            not isinstance(role, str) or role not in ("president", "examiner")
            for role in roles
        ):
            raise ValueError(f"{field}.eligible_roles est invalide.")
        if len(roles) != len(set(roles)):
            raise ValueError(f"{field}.eligible_roles contient un doublon.")
        teachers.append(
            Teacher(
                id=_require_text(item["id"], f"{field}.id"),
                can_preside="president" in roles,
                can_examine="examiner" in roles,
                domains=frozenset(teacher_domains),
                availability=_availability(
                    item["availability"],
                    f"{field}.availability",
                    day_count,
                    slot_count,
                ),
                max_sessions_per_day=_require_int(
                    item["max_sessions_per_day"],
                    f"{field}.max_sessions_per_day",
                    1,
                ),
            )
        )

    teacher_ids = {teacher.id for teacher in teachers}
    students: list[Student] = []
    for index, item in enumerate(raw_students):
        field = f"students[{index}]"
        item = _require_object(
            item,
            {"id", "domain", "supervisor_id", "eligible_final", "availability"},
            field,
        )
        supervisor_id = _require_text(item["supervisor_id"], f"{field}.supervisor_id")
        if supervisor_id not in teacher_ids:
            raise ValueError(f"{field}.supervisor_id ne reference aucun enseignant.")
        if type(item["eligible_final"]) is not bool:
            raise ValueError(f"{field}.eligible_final doit etre un booleen.")
        domain = _require_text(item["domain"], f"{field}.domain")
        if domain not in domains:
            raise ValueError(f"{field}.domain reference un domaine inconnu.")
        students.append(
            Student(
                id=_require_text(item["id"], f"{field}.id"),
                supervisor_id=supervisor_id,
                domain=domain,
                eligible_final=item["eligible_final"],
                availability=_availability(
                    item["availability"],
                    f"{field}.availability",
                    day_count,
                    slot_count,
                ),
            )
        )

    rooms: list[Room] = []
    for index, item in enumerate(raw_rooms):
        field = f"rooms[{index}]"
        item = _require_object(
            item, {"id", "max_sessions_per_day", "availability"}, field
        )
        rooms.append(
            Room(
                id=_require_text(item["id"], f"{field}.id"),
                availability=_availability(
                    item["availability"],
                    f"{field}.availability",
                    day_count,
                    slot_count,
                ),
                max_sessions_per_day=_require_int(
                    item["max_sessions_per_day"],
                    f"{field}.max_sessions_per_day",
                    1,
                ),
            )
        )

    return Instance(
        id=_require_text(data["instance_id"], "instance_id"),
        day_count=day_count,
        slot_count=slot_count,
        predefence_days=pre_days,
        final_defence_days=final_days,
        teachers=tuple(teachers),
        students=tuple(students),
        rooms=tuple(rooms),
    )


class ScheduleState:
    """Occupation des ressources, mise a jour et annulation d'un plan."""

    def __init__(self, instance: Instance):
        self.instance = instance
        self.teachers = {teacher.id: teacher for teacher in instance.teachers}
        self.rooms = {room.id: room for room in instance.rooms}
        self.teacher_slots: set[tuple[str, TimeSlot]] = set()
        self.teacher_daily: dict[tuple[str, int], int] = {}
        self.student_slots: set[tuple[str, TimeSlot]] = set()
        self.room_slots: set[tuple[str, TimeSlot]] = set()
        self.room_daily: dict[tuple[str, int], int] = {}
        self.plans: dict[str, StudentPlan] = {}

    def _events(self, plan: StudentPlan) -> tuple[Session, ...]:
        return (plan.predefence,) if plan.final is None else (plan.predefence, plan.final)

    def can_add(self, plan: StudentPlan) -> bool:
        for session in self._events(plan):
            student_key = (session.student_id, session.time)
            if student_key in self.student_slots:
                return False
            attendees = [session.president_id, session.examiner_id]
            if session.phase == "final":
                attendees.append(
                    next(
                        student.supervisor_id
                        for student in self.instance.students
                        if student.id == session.student_id
                    )
                )
            for teacher_id in attendees:
                if (teacher_id, session.time) in self.teacher_slots:
                    return False
                teacher = self.teachers[teacher_id]
                count = self.teacher_daily.get((teacher_id, session.time.day), 0)
                if count >= teacher.max_sessions_per_day:
                    return False
            if session.phase == "final":
                if session.room_id is None:
                    return False
                room = self.rooms[session.room_id]
                if (room.id, session.time) in self.room_slots:
                    return False
                count = self.room_daily.get((room.id, session.time.day), 0)
                if count >= room.max_sessions_per_day:
                    return False
        return True

    def add(self, plan: StudentPlan) -> None:
        self.plans[plan.predefence.student_id] = plan
        for session in self._events(plan):
            self.student_slots.add((session.student_id, session.time))
            attendees = [session.president_id, session.examiner_id]
            if session.phase == "final":
                attendees.append(
                    next(
                        student.supervisor_id
                        for student in self.instance.students
                        if student.id == session.student_id
                    )
                )
            for teacher_id in attendees:
                self.teacher_slots.add((teacher_id, session.time))
                key = (teacher_id, session.time.day)
                self.teacher_daily[key] = self.teacher_daily.get(key, 0) + 1
            if session.phase == "final" and session.room_id is not None:
                self.room_slots.add((session.room_id, session.time))
                key = (session.room_id, session.time.day)
                self.room_daily[key] = self.room_daily.get(key, 0) + 1

    def remove(self, plan: StudentPlan) -> None:
        del self.plans[plan.predefence.student_id]
        for session in self._events(plan):
            self.student_slots.remove((session.student_id, session.time))
            attendees = [session.president_id, session.examiner_id]
            if session.phase == "final":
                attendees.append(
                    next(
                        student.supervisor_id
                        for student in self.instance.students
                        if student.id == session.student_id
                    )
                )
            for teacher_id in attendees:
                self.teacher_slots.remove((teacher_id, session.time))
                key = (teacher_id, session.time.day)
                self.teacher_daily[key] -= 1
                if self.teacher_daily[key] == 0:
                    del self.teacher_daily[key]
            if session.phase == "final" and session.room_id is not None:
                self.room_slots.remove((session.room_id, session.time))
                key = (session.room_id, session.time.day)
                self.room_daily[key] -= 1
                if self.room_daily[key] == 0:
                    del self.room_daily[key]


def _jury_pairs(instance: Instance, student: Student) -> Iterator[tuple[Teacher, Teacher]]:
    for president in instance.teachers:
        if not president.can_preside:
            continue
        for examiner in instance.teachers:
            if (
                examiner.can_examine
                and examiner.id != president.id
                and student.domain in examiner.domains
                and (
                    not student.eligible_final
                    or (
                        president.id != student.supervisor_id
                        and examiner.id != student.supervisor_id
                    )
                )
            ):
                yield president, examiner


def _times(
    days: tuple[int, ...],
    slot_count: int,
    student: Student,
    attendees: tuple[Teacher, ...],
) -> Iterator[TimeSlot]:
    for day in days:
        for slot in range(slot_count):
            time_slot = TimeSlot(day, slot)
            if (
                time_slot in student.availability
                and all(time_slot in teacher.availability for teacher in attendees)
            ):
                yield time_slot


def _candidate_plans(
    instance: Instance, student: Student, state: ScheduleState
) -> Iterator[StudentPlan]:
    loads = {teacher.id: 0 for teacher in instance.teachers}
    for teacher_id, _ in state.teacher_slots:
        loads[teacher_id] += 1
    used_pairs = {
        (plan.president_id, plan.examiner_id) for plan in state.plans.values()
    }

    def pair_score(
        indexed_pair: tuple[int, tuple[Teacher, Teacher]]
    ) -> tuple[int, int, int, int]:
        index, (president, examiner) = indexed_pair
        increments = {president.id: 1, examiner.id: 1}
        if student.eligible_final:
            increments[president.id] += 1
            increments[examiner.id] += 1
            increments[student.supervisor_id] = 1
        resulting_loads = [
            loads[teacher.id] + increments.get(teacher.id, 0)
            for teacher in instance.teachers
        ]
        squared_loads = sum(load * load for load in resulting_loads)
        load_range = max(resulting_loads) - min(resulting_loads)
        new_pair = int((president.id, examiner.id) not in used_pairs)
        return squared_loads, load_range, new_pair, index

    pairs = sorted(enumerate(_jury_pairs(instance, student)), key=pair_score)
    for _, (president, examiner) in pairs:
        jury = (president, examiner)
        pre_times = tuple(
            _times(instance.predefence_days, instance.slot_count, student, jury)
        )
        if not pre_times:
            continue
        if not student.eligible_final:
            for pre_time in pre_times:
                yield StudentPlan(
                    president.id,
                    examiner.id,
                    Session(
                        student.id,
                        "predefence",
                        pre_time,
                        None,
                        president.id,
                        examiner.id,
                    ),
                    None,
                )
            continue

        supervisor = next(
            teacher
            for teacher in instance.teachers
            if teacher.id == student.supervisor_id
        )
        final_attendees = (president, examiner, supervisor)
        final_times = tuple(
            _times(
                instance.final_defence_days,
                instance.slot_count,
                student,
                final_attendees,
            )
        )
        if not final_times:
            continue
        for final_time in final_times:
            for room in instance.rooms:
                if final_time not in room.availability:
                    continue
                for pre_time in pre_times:
                    yield StudentPlan(
                        president.id,
                        examiner.id,
                        Session(
                            student.id,
                            "predefence",
                            pre_time,
                            None,
                            president.id,
                            examiner.id,
                        ),
                        Session(
                            student.id,
                            "final",
                            final_time,
                            room.id,
                            president.id,
                            examiner.id,
                        ),
                    )


def _placement_count(
    instance: Instance, student: Student, deadline: float
) -> int:
    """Compte les affectations du domaine de l'etudiant selon le modele."""
    teachers = {teacher.id: teacher for teacher in instance.teachers}
    count = 0
    for president, examiner in _jury_pairs(instance, student):
        if time.monotonic() >= deadline:
            raise TimeoutError
        jury = (president, examiner)
        pre_count = sum(
            1
            for _ in _times(
                instance.predefence_days, instance.slot_count, student, jury
            )
        )
        if pre_count == 0:
            continue
        if not student.eligible_final:
            count += pre_count
            continue

        final_attendees = (
            president,
            examiner,
            teachers[student.supervisor_id],
        )
        final_room_count = 0
        for final_time in _times(
            instance.final_defence_days,
            instance.slot_count,
            student,
            final_attendees,
        ):
            if time.monotonic() >= deadline:
                raise TimeoutError
            final_room_count += sum(
                final_time in room.availability for room in instance.rooms
            )
        count += pre_count * final_room_count
    return count


def _student_order(instance: Instance, deadline: float) -> tuple[Student, ...]:
    indexed = list(enumerate(instance.students))
    estimated = [
        (_placement_count(instance, student, deadline), index, student)
        for index, student in indexed
    ]
    estimated.sort(key=lambda item: (item[0], item[1]))
    if time.monotonic() >= deadline:
        raise TimeoutError
    return tuple(student for _, _, student in estimated)


def solve(
    instance: Instance, time_limit_seconds: float = 60.0, backtrack_depth: int = 1
) -> tuple[dict[str, object] | None, str]:
    if not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("La limite de temps doit etre positive.")
    if backtrack_depth < 0:
        raise ValueError("La profondeur de retour arriere doit etre positive ou nulle.")

    deadline = time.monotonic() + time_limit_seconds
    state = ScheduleState(instance)
    try:
        students = _student_order(instance, deadline)
    except TimeoutError:
        return None, "time_limit"
    timed_out = False

    def search(position: int) -> tuple[bool, int]:
        nonlocal timed_out
        if time.monotonic() >= deadline:
            timed_out = True
            return False, position
        if position == len(students):
            return True, position

        student = students[position]
        deepest_failure = position
        for plan in _candidate_plans(instance, student, state):
            if time.monotonic() >= deadline:
                timed_out = True
                return False, deepest_failure
            if not state.can_add(plan):
                continue
            state.add(plan)
            solved, failure_position = search(position + 1)
            if solved:
                return True, failure_position
            state.remove(plan)
            if timed_out:
                return False, failure_position
            deepest_failure = max(deepest_failure, failure_position)
            if failure_position - position > backtrack_depth:
                return False, failure_position
        return False, deepest_failure

    solved, _ = search(0)
    if not solved:
        status = "time_limit" if timed_out else "no_solution_found"
        return None, status

    sessions: list[dict[str, object]] = []
    for student in instance.students:
        plan = state.plans[student.id]
        sessions.append(plan.predefence.to_json())
        if plan.final is not None:
            sessions.append(plan.final.to_json())
    return {
        "schema_version": "4.0",
        "instance_id": instance.id,
        "sessions": sessions,
    }, "feasible"


def validate_solution(instance: Instance, solution: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(solution, dict):
        return ["La solution doit etre un objet JSON."]
    if set(solution) != {"schema_version", "instance_id", "sessions"}:
        errors.append("La solution doit contenir exactement schema_version, instance_id et sessions.")
    if solution.get("schema_version") != "4.0":
        errors.append("schema_version doit valoir '4.0'.")
    if solution.get("instance_id") != instance.id:
        errors.append("instance_id ne correspond pas a l'instance.")
    raw_sessions = solution.get("sessions")
    if not isinstance(raw_sessions, list):
        return errors + ["sessions doit etre une liste."]

    teachers = {teacher.id: teacher for teacher in instance.teachers}
    students = {student.id: student for student in instance.students}
    rooms = {room.id: room for room in instance.rooms}
    coverage: dict[tuple[str, str], list[dict[str, object]]] = {}
    teacher_slots: set[tuple[str, int, int]] = set()
    student_slots: set[tuple[str, int, int]] = set()
    room_slots: set[tuple[str, int, int]] = set()
    teacher_daily: dict[tuple[str, int], int] = {}
    room_daily: dict[tuple[str, int], int] = {}

    required = {
        "student_id",
        "phase",
        "day",
        "slot",
        "room_id",
        "president_id",
        "examiner_id",
    }
    for index, session in enumerate(raw_sessions):
        label = f"sessions[{index}]"
        if not isinstance(session, dict) or set(session) != required:
            errors.append(f"{label} a des champs manquants ou supplementaires.")
            continue
        student_id = session["student_id"]
        phase = session["phase"]
        if student_id not in students or phase not in ("predefence", "final"):
            errors.append(f"{label} reference un etudiant ou une phase inconnue.")
            continue
        student = students[student_id]
        day, slot = session["day"], session["slot"]
        if type(day) is not int or type(slot) is not int:
            errors.append(f"{label} day et slot doivent etre des entiers.")
            continue
        time_slot = TimeSlot(day, slot)
        if not (0 <= day < instance.day_count and 0 <= slot < instance.slot_count):
            errors.append(f"{label} est hors de l'horizon.")
            continue
        coverage.setdefault((student_id, phase), []).append(session)
        allowed_days = (
            instance.predefence_days if phase == "predefence" else instance.final_defence_days
        )
        if day not in allowed_days:
            errors.append(f"{label} est place dans la mauvaise periode.")

        president_id = session["president_id"]
        examiner_id = session["examiner_id"]
        if president_id not in teachers or examiner_id not in teachers:
            errors.append(f"{label} reference un enseignant inconnu.")
            continue
        president = teachers[president_id]
        examiner = teachers[examiner_id]
        if not president.can_preside:
            errors.append(f"{label}: president non habilite.")
        if not examiner.can_examine or student.domain not in examiner.domains:
            errors.append(f"{label}: examinateur non habilite ou hors domaine.")
        attendees = [president_id, examiner_id]
        if president_id == examiner_id:
            errors.append(f"{label}: president et examinateur doivent etre distincts.")
        if phase == "predefence":
            if session["room_id"] is not None:
                errors.append(f"{label}: une pre-soutenance ne doit pas avoir de salle.")
            if time_slot not in student.availability:
                errors.append(f"{label}: etudiant indisponible.")
        else:
            room_id = session["room_id"]
            if not student.eligible_final:
                errors.append(f"{label}: cet etudiant n'est pas eligible en finale.")
            if student.supervisor_id in attendees:
                errors.append(f"{label}: l'encadrant doit etre distinct du jury.")
            attendees.append(student.supervisor_id)
            if room_id not in rooms:
                errors.append(f"{label}: salle inconnue.")
            else:
                room = rooms[room_id]
                if time_slot not in room.availability:
                    errors.append(f"{label}: salle indisponible.")
                room_key = (room_id, day, slot)
                if room_key in room_slots:
                    errors.append(f"{label}: salle en chevauchement.")
                room_slots.add(room_key)
                key = (room_id, day)
                room_daily[key] = room_daily.get(key, 0) + 1
                if room_daily[key] > room.max_sessions_per_day:
                    errors.append(f"{label}: plafond journalier de la salle depasse.")
            if time_slot not in student.availability:
                errors.append(f"{label}: etudiant indisponible.")
        if time_slot not in president.availability or time_slot not in examiner.availability:
            errors.append(f"{label}: enseignant indisponible.")
        student_key = (student_id, day, slot)
        if student_key in student_slots:
            errors.append(f"{label}: etudiant en chevauchement.")
        student_slots.add(student_key)
        for teacher_id in attendees:
            teacher = teachers[teacher_id]
            if time_slot not in teacher.availability:
                errors.append(f"{label}: enseignant indisponible.")
            key = (teacher_id, day, slot)
            if key in teacher_slots:
                errors.append(f"{label}: enseignant en chevauchement.")
            teacher_slots.add(key)
            daily_key = (teacher_id, day)
            teacher_daily[daily_key] = teacher_daily.get(daily_key, 0) + 1
            if teacher_daily[daily_key] > teacher.max_sessions_per_day:
                errors.append(f"{label}: plafond journalier de l'enseignant depasse.")

    for student in instance.students:
        expected = ["predefence"] + (["final"] if student.eligible_final else [])
        for phase in expected:
            records = coverage.get((student.id, phase), [])
            if len(records) != 1:
                errors.append(
                    f"{student.id}: attendu une seule seance '{phase}', trouve {len(records)}."
                )
        if not student.eligible_final and coverage.get((student.id, "final")):
            errors.append(f"{student.id}: finale interdite.")
        pre = coverage.get((student.id, "predefence"), [])
        final = coverage.get((student.id, "final"), [])
        if len(pre) == 1 and len(final) == 1:
            for role in ("president_id", "examiner_id"):
                if pre[0][role] != final[0][role]:
                    errors.append(f"{student.id}: rupture de continuite du jury.")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Glouton A/R1 pour les soutenances.")
    parser.add_argument("instance", type=Path, help="fichier JSON d'instance")
    parser.add_argument("solution", type=Path, help="fichier JSON de sortie")
    parser.add_argument("--time-limit", type=float, default=60.0, help="limite en secondes")
    parser.add_argument(
        "--backtrack-depth",
        type=int,
        default=1,
        help="nombre maximum de decisions etudiantes remises en cause",
    )
    parser.add_argument(
        "--validator",
        type=Path,
        help="chemin du validateur officiel (detecte automatiquement dans le dossier)",
    )
    args = parser.parse_args()

    try:
        instance = load_instance(args.instance)
        solution, status = solve(instance, args.time_limit, args.backtrack_depth)
        if solution is None:
            print(f"Aucune solution trouvee ({status}); cela ne prouve pas l'irrealisabilite.")
            return 2
        args.solution.parent.mkdir(parents=True, exist_ok=True)
        args.solution.write_text(
            json.dumps(solution, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        exported = json.loads(args.solution.read_text(encoding="utf-8"))
        errors = validate_solution(instance, exported)
        if errors:
            print("Le fichier exporte est invalide :", file=sys.stderr)
            for error in errors:
                print(f"- {error}", file=sys.stderr)
            return 3
        validator = args.validator or Path(__file__).with_name("validator.py")
        if validator.is_file():
            result = subprocess.run(
                [
                    sys.executable,
                    str(validator),
                    str(args.instance),
                    str(args.solution),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            if not result.stdout:
                print("Le validateur officiel n'a renvoye aucun rapport.", file=sys.stderr)
                if result.stderr:
                    print(result.stderr, file=sys.stderr, end="")
                return 3
            try:
                report = json.loads(result.stdout)
            except json.JSONDecodeError as error:
                print(
                    f"Le validateur officiel a renvoye un JSON invalide : {error}",
                    file=sys.stderr,
                )
                return 3
            print(json.dumps(report, ensure_ascii=False, indent=2))
            if result.returncode != 0 or not isinstance(report, dict) or report.get("valid") is not True:
                if result.stderr:
                    print(result.stderr, file=sys.stderr, end="")
                return 3
        else:
            print(
                "Planning valide par les controles internes. "
                "Validateur officiel introuvable ; executer validator.py avant la remise."
            )
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
