"""SQLAlchemy ORM models for DinoSpeak."""

from app.models.academy import (
    AcademyAssignment,
    AcademyClass,
    AcademyClassEntitlement,
    AcademyLiveAttendance,
    AcademyLiveDoubt,
    AcademySubmission,
    AcademyVideoProgress,
    AcademyXpTransaction,
)
from app.models.admin import AdminAccount, AdminSession, SystemRuntimeSecret
from app.models.adventure import (
    AdventureRound,
    StudentAdventureMilestone,
    StudentAdventureRoundRecord,
    StudentAdventureState,
)
from app.models.fun_zone import (
    FunDrawingTemplate,
    FunMediaBlob,
    FunRhyme,
    FunStory,
    FunStoryPage,
    FunStoryQuizQuestion,
    FunStudentArtwork,
    FunStudentLessonProgress,
    FunStudentRhymeProgress,
    FunStudentStoryProgress,
    FunStudentTracingProgress,
    FunTracingItem,
)
from app.models.learning import LearningTopic, StudentQuizAttempt, TopicQuizQuestion
from app.models.module_rounds import ModuleRound, StudentModuleRoundRecord
from app.models.rewards import (
    DinoAccessory,
    GameAttempt,
    Reward,
    StudentProgress,
    StudentReward,
    StudentShopItem,
)
from app.models.speaking import SpeakingAttempt, SpeakingConversationMessage
from app.models.student import Student
from app.models.study import (
    AIStudyNote,
    Chapter,
    DirectPdfBlob,
    DirectStudyPdf,
    StudyMaterial,
    StudyMaterialBlob,
    Subject,
)
from app.models.teacher import (
    TeacherAccount,
    TeacherClassAssignment,
    TeacherSession,
)

__all__ = [
    "AdminAccount",
    "AdminSession",
    "SystemRuntimeSecret",
    "AcademyClass",
    "AcademyClassEntitlement",
    "AcademyXpTransaction",
    "AcademyVideoProgress",
    "AcademyLiveAttendance",
    "AcademyLiveDoubt",
    "AcademyAssignment",
    "AcademySubmission",
    "AdventureRound",
    "StudentAdventureState",
    "StudentAdventureRoundRecord",
    "StudentAdventureMilestone",
    "ModuleRound",
    "StudentModuleRoundRecord",
    "DinoAccessory",
    "Student",
    "Subject",
    "Chapter",
    "StudyMaterial",
    "StudyMaterialBlob",
    "DirectStudyPdf",
    "DirectPdfBlob",
    "AIStudyNote",
    "LearningTopic",
    "TopicQuizQuestion",
    "StudentQuizAttempt",
    "SpeakingAttempt",
    "SpeakingConversationMessage",
    "Reward",
    "StudentReward",
    "GameAttempt",
    "StudentProgress",
    "StudentShopItem",
    "FunDrawingTemplate",
    "FunStudentArtwork",
    "FunTracingItem",
    "FunStudentTracingProgress",
    "FunStory",
    "FunStoryPage",
    "FunStoryQuizQuestion",
    "FunStudentStoryProgress",
    "FunRhyme",
    "FunStudentRhymeProgress",
    "FunStudentLessonProgress",
    "FunMediaBlob",
    "TeacherAccount",
    "TeacherSession",
    "TeacherClassAssignment",
]
