from datetime import date, time
from fastapi import HTTPException
import test_exam_result_entry as fixture
from app.routers.exam_timetable import create_timetable_entry, update_timetable_entry, delete_timetable_entry, _entry_query
from app.schemas.exam_timetable import ExamTimetableWrite

import unittest

class TimetableTests(unittest.TestCase):
    setUp = fixture.ExamResultEntryTests.setUp

    def payload(self, paper=1, start=9, end=10):
        return ExamTimetableWrite(exam_paper_id=paper, exam_date=date(2026,10,2), start_time=time(start), end_time=time(end))

    def test_create_duration_overlap_and_adjacent_period(self):
        self.actor.org_role = "admin"
        first = create_timetable_entry(self.payload(), self.db, self.actor)
        self.assertEqual(first.duration_minutes, 60)
        with self.assertRaises(HTTPException) as caught:
            create_timetable_entry(self.payload(paper=2), self.db, self.actor)
        self.assertEqual(caught.exception.status_code, 409)
        second = create_timetable_entry(self.payload(paper=2,start=10,end=11), self.db, self.actor)
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(_entry_query(self.db, 2).count(), 0)

    def test_teacher_cannot_write_and_published_cannot_edit(self):
        self.actor.org_role = "teacher"
        with self.assertRaises(HTTPException) as caught:
            create_timetable_entry(self.payload(), self.db, self.actor)
        self.assertEqual(caught.exception.status_code, 403)
        self.actor.org_role = "admin"
        entry = create_timetable_entry(self.payload(), self.db, self.actor)
        self.exam.is_published = True
        self.db.commit()
        with self.assertRaises(HTTPException) as caught:
            update_timetable_entry(entry.id, self.payload(), self.db, self.actor)
        self.assertEqual(caught.exception.status_code, 409)
        with self.assertRaises(HTTPException):
            delete_timetable_entry(entry.id, self.db, self.actor)

    def test_dates_outside_exam_rejected(self):
        self.actor.org_role = "admin"
        payload = self.payload().model_copy(update={"exam_date":date(2027,1,1)})
        with self.assertRaises(HTTPException) as caught:
            create_timetable_entry(payload, self.db, self.actor)
        self.assertEqual(caught.exception.status_code, 422)
