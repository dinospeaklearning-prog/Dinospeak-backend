from fastapi import APIRouter

from app.api.v1.achievements import router as achievements_router
from app.api.v1.academy_admin import router as academy_admin_router
from app.api.v1.academy_student import router as academy_student_router
from app.api.v1.admin import router as admin_router
from app.api.v1.admin_adventure import router as admin_adventure_router
from app.api.v1.admin_direct_pdfs import router as admin_direct_pdfs_router
from app.api.v1.admin_engagement import router as admin_engagement_router
from app.api.v1.admin_fun_zone import router as admin_fun_zone_router
from app.api.v1.admin_learning import router as admin_learning_router
from app.api.v1.admin_rounds import router as admin_rounds_router
from app.api.v1.admin_scheduling import router as admin_scheduling_router
from app.api.v1.admin_study import router as admin_study_router
from app.api.v1.admin_teachers import router as admin_teachers_router
from app.api.v1.advertisements import router as advertisements_router
from app.api.v1.courses import router as courses_router
from app.api.v1.health import router as health_router
from app.api.v1.live_classroom import router as live_classroom_router
from app.api.v1.mastery import router as mastery_router
from app.api.v1.payments import router as payments_router
from app.api.v1.step6_academy import router as step6_academy_router
from app.api.v1.student_adventure import router as student_adventure_router
from app.api.v1.student_fun_zone import router as student_fun_zone_router
from app.api.v1.student_games import router as student_games_router
from app.api.v1.student_learning import router as student_learning_router
from app.api.v1.student_modules import router as student_modules_router
from app.api.v1.student_notes import router as student_notes_router
from app.api.v1.student_speaking import router as student_speaking_router
from app.api.v1.students import router as students_router
from app.api.v1.teacher import router as teacher_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(students_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(admin_adventure_router)
api_v1_router.include_router(admin_rounds_router)
api_v1_router.include_router(admin_study_router)
api_v1_router.include_router(admin_direct_pdfs_router)
api_v1_router.include_router(admin_learning_router)
api_v1_router.include_router(admin_engagement_router)
api_v1_router.include_router(admin_fun_zone_router)
api_v1_router.include_router(admin_teachers_router)
api_v1_router.include_router(admin_scheduling_router)
api_v1_router.include_router(student_notes_router)
api_v1_router.include_router(student_learning_router)
api_v1_router.include_router(student_speaking_router)
api_v1_router.include_router(student_adventure_router)
api_v1_router.include_router(student_fun_zone_router)
api_v1_router.include_router(academy_admin_router)
api_v1_router.include_router(academy_student_router)
api_v1_router.include_router(live_classroom_router)
api_v1_router.include_router(mastery_router)
api_v1_router.include_router(step6_academy_router)
api_v1_router.include_router(student_games_router)
api_v1_router.include_router(student_modules_router)
api_v1_router.include_router(teacher_router)
api_v1_router.include_router(courses_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(advertisements_router)
api_v1_router.include_router(achievements_router)
