"""Seed data helpers for Dino Drawing & Colouring templates/lessons and Trace with Dino."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fun_zone import FunDrawingTemplate, FunTracingItem

# Crisp geometric 0..100 normalized stroke-paths for digits 0-9, uppercase A-Z, lowercase a-z, Tamil, shapes, patterns
_GLYPH_STROKES_100: dict[str, list[dict[str, Any]]] = {
    "A": [
        {"label": "1", "points": [[50, 14], [22, 86]]},
        {"label": "2", "points": [[50, 14], [78, 86]]},
        {"label": "3", "points": [[33, 58], [67, 58]]},
    ],
    "B": [
        {"label": "1", "points": [[28, 14], [28, 86]]},
        {"label": "2", "points": [[28, 14], [62, 16], [70, 32], [60, 48], [28, 48]]},
        {"label": "3", "points": [[28, 48], [66, 50], [74, 68], [64, 86], [28, 86]]},
    ],
    "C": [
        {"label": "1", "points": [[74, 26], [56, 14], [34, 22], [24, 50], [34, 78], [56, 86], [74, 74]]},
    ],
    "D": [
        {"label": "1", "points": [[28, 14], [28, 86]]},
        {"label": "2", "points": [[28, 14], [60, 18], [76, 50], [60, 82], [28, 86]]},
    ],
    "E": [
        {"label": "1", "points": [[30, 14], [30, 86]]},
        {"label": "2", "points": [[30, 14], [72, 14]]},
        {"label": "3", "points": [[30, 50], [64, 50]]},
        {"label": "4", "points": [[30, 86], [72, 86]]},
    ],
    "F": [
        {"label": "1", "points": [[30, 14], [30, 86]]},
        {"label": "2", "points": [[30, 14], [72, 14]]},
        {"label": "3", "points": [[30, 50], [64, 50]]},
    ],
    "G": [
        {"label": "1", "points": [[74, 26], [54, 14], [32, 24], [24, 50], [32, 78], [56, 86], [74, 72], [74, 52], [54, 52]]},
    ],
    "H": [
        {"label": "1", "points": [[28, 14], [28, 86]]},
        {"label": "2", "points": [[72, 14], [72, 86]]},
        {"label": "3", "points": [[28, 50], [72, 50]]},
    ],
    "I": [
        {"label": "1", "points": [[50, 14], [50, 86]]},
        {"label": "2", "points": [[32, 14], [68, 14]]},
        {"label": "3", "points": [[32, 86], [68, 86]]},
    ],
    "J": [
        {"label": "1", "points": [[58, 14], [58, 68], [44, 86], [28, 76]]},
        {"label": "2", "points": [[34, 14], [76, 14]]},
    ],
    "K": [
        {"label": "1", "points": [[30, 14], [30, 86]]},
        {"label": "2", "points": [[72, 14], [30, 52]]},
        {"label": "3", "points": [[42, 42], [74, 86]]},
    ],
    "L": [
        {"label": "1", "points": [[30, 14], [30, 86], [74, 86]]},
    ],
    "M": [
        {"label": "1", "points": [[22, 14], [22, 86]]},
        {"label": "2", "points": [[22, 14], [50, 60], [78, 14]]},
        {"label": "3", "points": [[78, 14], [78, 86]]},
    ],
    "N": [
        {"label": "1", "points": [[26, 14], [26, 86]]},
        {"label": "2", "points": [[26, 14], [74, 86]]},
        {"label": "3", "points": [[74, 14], [74, 86]]},
    ],
    "O": [
        {"label": "1", "points": [[50, 14], [24, 30], [22, 54], [30, 78], [50, 86], [72, 76], [78, 50], [70, 24], [50, 14]]},
    ],
    "P": [
        {"label": "1", "points": [[30, 14], [30, 86]]},
        {"label": "2", "points": [[30, 14], [66, 16], [74, 34], [64, 52], [30, 52]]},
    ],
    "Q": [
        {"label": "1", "points": [[50, 14], [24, 30], [24, 68], [50, 84], [74, 68], [74, 30], [50, 14]]},
        {"label": "2", "points": [[56, 66], [80, 88]]},
    ],
    "R": [
        {"label": "1", "points": [[28, 14], [28, 86]]},
        {"label": "2", "points": [[28, 14], [64, 16], [72, 34], [60, 50], [28, 50]]},
        {"label": "3", "points": [[48, 50], [76, 86]]},
    ],
    "S": [
        {"label": "1", "points": [[72, 22], [50, 14], [28, 26], [36, 46], [68, 56], [72, 76], [48, 86], [26, 76]]},
    ],
    "T": [
        {"label": "1", "points": [[20, 14], [80, 14]]},
        {"label": "2", "points": [[50, 14], [50, 86]]},
    ],
    "U": [
        {"label": "1", "points": [[26, 14], [26, 66], [42, 86], [58, 86], [74, 66], [74, 14]]},
    ],
    "V": [
        {"label": "1", "points": [[22, 14], [50, 86], [78, 14]]},
    ],
    "W": [
        {"label": "1", "points": [[18, 14], [34, 86], [50, 42], [66, 86], [82, 14]]},
    ],
    "X": [
        {"label": "1", "points": [[24, 14], [76, 86]]},
        {"label": "2", "points": [[76, 14], [24, 86]]},
    ],
    "Y": [
        {"label": "1", "points": [[22, 14], [50, 50]]},
        {"label": "2", "points": [[78, 14], [50, 50]]},
        {"label": "3", "points": [[50, 50], [50, 86]]},
    ],
    "Z": [
        {"label": "1", "points": [[22, 16], [78, 16], [22, 84], [78, 84]]},
    ],
    "0": [
        {"label": "1", "points": [[50, 14], [28, 32], [28, 68], [50, 86], [72, 68], [72, 32], [50, 14]]},
    ],
    "1": [
        {"label": "1", "points": [[36, 26], [52, 14], [52, 86]]},
        {"label": "2", "points": [[34, 86], [70, 86]]},
    ],
    "2": [
        {"label": "1", "points": [[28, 28], [46, 14], [68, 24], [66, 48], [26, 84], [74, 84]]},
    ],
    "3": [
        {"label": "1", "points": [[28, 22], [52, 14], [70, 28], [54, 48], [38, 48]]},
        {"label": "2", "points": [[54, 48], [72, 66], [54, 86], [26, 78]]},
    ],
    "4": [
        {"label": "1", "points": [[60, 14], [24, 62], [76, 62]]},
        {"label": "2", "points": [[60, 14], [60, 86]]},
    ],
    "5": [
        {"label": "1", "points": [[70, 14], [32, 14], [30, 48], [58, 46], [72, 64], [56, 86], [28, 78]]},
    ],
    "6": [
        {"label": "1", "points": [[64, 16], [42, 22], [28, 50], [32, 78], [54, 86], [72, 72], [64, 52], [32, 54]]},
    ],
    "7": [
        {"label": "1", "points": [[24, 16], [76, 16], [40, 86]]},
    ],
    "8": [
        {"label": "1", "points": [[50, 14], [30, 30], [50, 48], [70, 68], [50, 86], [30, 68], [50, 48], [70, 30], [50, 14]]},
    ],
    "9": [
        {"label": "1", "points": [[70, 36], [52, 16], [30, 28], [34, 48], [68, 48], [68, 86]]},
    ],
}

# Authentic lowercase letterforms (midline ~44, baseline ~84, ascenders ~16, descenders ~94)
_LOWERCASE_STROKES_100: dict[str, list[dict[str, Any]]] = {
    "a": [{"label": "1", "points": [[64, 48], [46, 42], [30, 54], [32, 74], [48, 84], [64, 72]]}, {"label": "2", "points": [[64, 44], [64, 84]]}],
    "b": [{"label": "1", "points": [[30, 16], [30, 84]]}, {"label": "2", "points": [[30, 54], [48, 42], [68, 52], [68, 74], [48, 84], [30, 74]]}],
    "c": [{"label": "1", "points": [[68, 48], [50, 42], [32, 52], [32, 74], [50, 84], [68, 76]]}],
    "d": [{"label": "1", "points": [[66, 52], [48, 42], [30, 54], [30, 74], [48, 84], [66, 72]]}, {"label": "2", "points": [[66, 16], [66, 84]]}],
    "e": [{"label": "1", "points": [[30, 62], [70, 62], [64, 44], [44, 42], [30, 56], [34, 78], [54, 84], [68, 76]]}],
    "f": [{"label": "1", "points": [[66, 22], [52, 16], [42, 28], [42, 84]]}, {"label": "2", "points": [[28, 48], [62, 48]]}],
    "g": [{"label": "1", "points": [[66, 48], [48, 42], [30, 54], [32, 74], [50, 82], [66, 70]]}, {"label": "2", "points": [[66, 44], [66, 84], [52, 94], [32, 90]]}],
    "h": [{"label": "1", "points": [[30, 16], [30, 84]]}, {"label": "2", "points": [[30, 56], [48, 42], [68, 50], [68, 84]]}],
    "i": [{"label": "1", "points": [[50, 44], [50, 84]]}, {"label": "2", "points": [[50, 26], [50, 30]]}],
    "j": [{"label": "1", "points": [[56, 44], [56, 84], [42, 94], [28, 88]]}, {"label": "2", "points": [[56, 26], [56, 30]]}],
    "k": [{"label": "1", "points": [[30, 16], [30, 84]]}, {"label": "2", "points": [[66, 44], [30, 64]]}, {"label": "3", "points": [[42, 58], [68, 84]]}],
    "l": [{"label": "1", "points": [[50, 16], [50, 84]]}],
    "m": [{"label": "1", "points": [[20, 44], [20, 84]]}, {"label": "2", "points": [[20, 54], [34, 42], [50, 52], [50, 84]]}, {"label": "3", "points": [[50, 54], [66, 42], [80, 52], [80, 84]]}],
    "n": [{"label": "1", "points": [[30, 44], [30, 84]]}, {"label": "2", "points": [[30, 54], [48, 42], [68, 52], [68, 84]]}],
    "o": [{"label": "1", "points": [[50, 42], [30, 52], [30, 74], [50, 84], [70, 74], [70, 52], [50, 42]]}],
    "p": [{"label": "1", "points": [[32, 42], [32, 94]]}, {"label": "2", "points": [[32, 52], [50, 42], [70, 52], [70, 72], [50, 82], [32, 72]]}],
    "q": [{"label": "1", "points": [[68, 52], [50, 42], [30, 52], [30, 72], [50, 82], [68, 72]]}, {"label": "2", "points": [[68, 44], [68, 94], [78, 88]]}],
    "r": [{"label": "1", "points": [[34, 44], [34, 84]]}, {"label": "2", "points": [[34, 56], [50, 42], [68, 46]]}],
    "s": [{"label": "1", "points": [[66, 46], [48, 42], [32, 50], [40, 62], [64, 68], [66, 80], [48, 84], [32, 78]]}],
    "t": [{"label": "1", "points": [[50, 20], [50, 78], [64, 84]]}, {"label": "2", "points": [[32, 44], [66, 44]]}],
    "u": [{"label": "1", "points": [[30, 44], [30, 72], [46, 84], [64, 76]]}, {"label": "2", "points": [[66, 44], [66, 84]]}],
    "v": [{"label": "1", "points": [[28, 44], [50, 84], [72, 44]]}],
    "w": [{"label": "1", "points": [[20, 44], [35, 84], [50, 56], [65, 84], [80, 44]]}],
    "x": [{"label": "1", "points": [[30, 44], [70, 84]]}, {"label": "2", "points": [[70, 44], [30, 84]]}],
    "y": [{"label": "1", "points": [[30, 44], [50, 74]]}, {"label": "2", "points": [[70, 44], [36, 94]]}],
    "z": [{"label": "1", "points": [[28, 44], [72, 44], [28, 84], [72, 84]]}],
}

_ALPHA_WORDS = [
    ("A", "A for Apple", "A - ஆப்பிள்", "apple"),
    ("B", "B for Ball", "B - பந்து", "ball"),
    ("C", "C for Cat", "C - பூனை", "cat"),
    ("D", "D for Dinosaur", "D - டைனோசர்", "dino"),
    ("E", "E for Elephant", "E - யானை", "elephant"),
    ("F", "F for Fish", "F - மீன்", "fish"),
    ("G", "G for Grapes", "G - திராட்சை", "grapes"),
    ("H", "H for House", "H - வீடு", "house"),
    ("I", "I for Ice Cream", "I - ஐஸ்கிரீம்", "icecream"),
    ("J", "J for Jug", "J - கூஜா", "jug"),
    ("K", "K for Kite", "K - காற்றாடி", "kite"),
    ("L", "L for Lion", "L - சிங்கம்", "lion"),
    ("M", "M for Mango", "M - மாம்பழம்", "mango"),
    ("N", "N for Nest", "N - கூடு", "nest"),
    ("O", "O for Orange", "O - ஆரஞ்சு", "orange"),
    ("P", "P for Parrot", "P - கிளி", "parrot"),
    ("Q", "Q for Queen", "Q - ராணி", "crown"),
    ("R", "R for Rainbow", "R - வானவில்", "rainbow"),
    ("S", "S for Sun", "S - சூரியன்", "sun"),
    ("T", "T for Tree", "T - மரம்", "tree"),
    ("U", "U for Umbrella", "U - குடை", "umbrella"),
    ("V", "V for Van", "V - வாகனம்", "car"),
    ("W", "W for Whale", "W - திமிங்கலம்", "fish"),
    ("X", "X for Xylophone", "X - இசைக்கருவி", "music"),
    ("Y", "Y for Yacht", "Y - படகு", "boat"),
    ("Z", "Z for Zebra", "Z - வரிக்குதிரை", "zebra"),
]

_TAMIL_TRACING = [
    ("அ", "அ - அம்மா (Mother)", "அ - அம்மா", "heart"),
    ("ஆ", "ஆ - ஆடு (Goat)", "ஆ - ஆடு", "nature"),
    ("இ", "இ - இலை (Leaf)", "இ - இலை", "tree"),
    ("ஈ", "ஈ - ஈசல் / ஈ", "ஈ - பறவை", "bird"),
    ("உ", "உ - உரல்", "உ - உலகம்", "sun"),
    ("ஊ", "ஊ - ஊஞ்சல் (Swing)", "ஊ - ஊஞ்சல்", "rainbow"),
    ("எ", "எ - எலி (Mouse)", "எ - எலி", "cat"),
    ("ஏ", "ஏ - ஏணி (Ladder)", "ஏ - ஏணி", "house"),
    ("ஐ", "ஐ - ஐந்து (Five)", "ஐ - ஐந்து", "star"),
    ("ஒ", "ஒ - ஒட்டகம் (Camel)", "ஒ - ஒட்டகம்", "dino"),
    ("ஓ", "ஓ - ஓடம் (Boat)", "ஓ - ஓடம்", "boat"),
    ("ஔ", "ஔ - ஔவையார்", "ஔ - ஔவை", "book"),
    ("ஃ", "ஃ - ஆய்த எழுத்து", "ஃ - எஃகு", "star"),
    ("க", "க - கண் (Eye)", "க - கப்பல்", "boat"),
    ("ச", "ச - சக்கரம் (Wheel)", "ச - சங்கு", "circle"),
    ("ட", "ட - பட்டம் (Kite)", "ட - வட்டம்", "kite"),
    ("த", "த - தாமரை (Lotus)", "த - தமிழ்", "flower"),
    ("ப", "ப - பந்து (Ball)", "ப - பறவை", "ball"),
]

# Educationally authored multi-stroke vector paths for Tamil Uyir & Mei letters (0..100 grid)
_TAMIL_STROKES_100: dict[str, list[dict[str, Any]]] = {
    "அ": [
        {"label": "1", "points": [[46, 34], [36, 26], [28, 36], [38, 46], [50, 38], [52, 22], [32, 22], [22, 46], [36, 68], [62, 66]]},
        {"label": "2", "points": [[56, 46], [76, 46], [76, 22], [76, 78]]},
    ],
    "ஆ": [
        {"label": "1", "points": [[42, 34], [32, 26], [24, 36], [34, 46], [46, 38], [46, 22], [26, 22], [20, 46], [34, 68], [58, 66]]},
        {"label": "2", "points": [[52, 46], [70, 46], [70, 22], [70, 74]]},
        {"label": "3", "points": [[70, 74], [52, 84], [36, 78]]},
    ],
    "இ": [
        {"label": "1", "points": [[46, 32], [36, 24], [28, 34], [38, 44], [50, 36], [52, 20], [28, 22], [22, 48], [40, 68], [68, 66], [74, 44], [62, 34], [52, 54], [54, 82]]},
    ],
    "ஈ": [
        {"label": "1", "points": [[26, 78], [26, 24], [74, 24], [74, 78]]},
        {"label": "2", "points": [[48, 24], [48, 78]]},
        {"label": "3", "points": [[42, 50], [34, 44], [28, 52], [38, 60], [44, 52]]},
        {"label": "4", "points": [[68, 50], [60, 44], [54, 52], [64, 60], [70, 52]]},
    ],
    "உ": [
        {"label": "1", "points": [[42, 34], [34, 24], [24, 34], [34, 46], [48, 38], [52, 20], [74, 24], [74, 52], [30, 76], [78, 76]]},
    ],
    "ஊ": [
        {"label": "1", "points": [[36, 36], [28, 26], [20, 36], [28, 46], [40, 38], [44, 22], [62, 24], [62, 52], [24, 74], [62, 74]]},
        {"label": "2", "points": [[66, 38], [80, 38], [80, 76], [64, 76]]},
    ],
    "எ": [
        {"label": "1", "points": [[44, 46], [34, 38], [26, 48], [36, 58], [48, 48], [50, 26], [28, 24], [22, 52], [34, 76], [76, 76], [76, 24]]},
    ],
    "ஏ": [
        {"label": "1", "points": [[44, 44], [34, 36], [26, 46], [36, 56], [48, 46], [50, 24], [28, 24], [22, 52], [34, 72], [76, 72], [76, 24]]},
        {"label": "2", "points": [[76, 72], [64, 86]]},
    ],
    "ஐ": [
        {"label": "1", "points": [[34, 48], [26, 40], [18, 50], [28, 60], [38, 50], [42, 32], [58, 32], [58, 54], [22, 74], [78, 74], [78, 28], [62, 26]]},
    ],
    "ஒ": [
        {"label": "1", "points": [[46, 34], [36, 26], [28, 36], [38, 46], [50, 38], [52, 22], [28, 24], [24, 52], [44, 68], [68, 64], [72, 42], [60, 34], [52, 54], [52, 80], [74, 80], [74, 48]]},
    ],
    "ஓ": [
        {"label": "1", "points": [[42, 34], [32, 26], [24, 36], [34, 46], [46, 38], [48, 22], [26, 24], [22, 52], [40, 66], [62, 62], [66, 42], [54, 34], [48, 54], [48, 76], [68, 76]]},
        {"label": "2", "points": [[68, 76], [54, 86], [36, 82]]},
    ],
    "ஔ": [
        {"label": "1", "points": [[36, 36], [28, 28], [20, 38], [30, 46], [40, 38], [42, 24], [24, 24], [22, 52], [38, 66], [54, 62], [54, 42], [44, 42], [44, 76], [60, 76]]},
        {"label": "2", "points": [[64, 30], [78, 30], [78, 76], [64, 76], [64, 52], [78, 52]]},
    ],
    "ஃ": [
        {"label": "1", "points": [[50, 22], [44, 28], [50, 34], [56, 28], [50, 22]]},
        {"label": "2", "points": [[30, 62], [24, 68], [30, 74], [36, 68], [30, 62]]},
        {"label": "3", "points": [[70, 62], [64, 68], [70, 74], [76, 68], [70, 62]]},
    ],
    "க": [
        {"label": "1", "points": [[24, 26], [76, 26]]},
        {"label": "2", "points": [[50, 26], [50, 78]]},
        {"label": "3", "points": [[26, 48], [74, 48], [74, 72], [58, 78], [42, 72]]},
    ],
    "ச": [
        {"label": "1", "points": [[30, 24], [72, 24], [72, 50], [28, 50], [28, 76], [74, 76]]},
    ],
    "ட": [
        {"label": "1", "points": [[28, 22], [28, 78], [78, 78]]},
    ],
    "த": [
        {"label": "1", "points": [[26, 26], [72, 26]]},
        {"label": "2", "points": [[48, 26], [48, 76]]},
        {"label": "3", "points": [[26, 48], [70, 48], [70, 76], [78, 84]]},
    ],
    "ப": [
        {"label": "1", "points": [[26, 24], [26, 78], [74, 78], [74, 24]]},
    ],
}

_SHAPE_TRACING = [
    ("Circle", "Circle Shape", "வட்டம்", "circle", [{"label": "1", "points": [[50, 14], [24, 28], [16, 52], [26, 76], [50, 86], [74, 76], [84, 52], [74, 28], [50, 14]]}]),
    ("Triangle", "Triangle Shape", "முக்கோணம்", "triangle", [{"label": "1", "points": [[50, 14], [18, 84], [82, 84], [50, 14]]}]),
    ("Square", "Square Shape", "சதுரம்", "square", [{"label": "1", "points": [[20, 20], [80, 20], [80, 80], [20, 80], [20, 20]]}]),
    ("Rectangle", "Rectangle Shape", "செவ்வகம்", "rect", [{"label": "1", "points": [[14, 28], [86, 28], [86, 72], [14, 72], [14, 28]]}]),
    ("Star", "Star Shape", "நட்சத்திரம்", "star", [{"label": "1", "points": [[50, 12], [60, 38], [88, 38], [65, 56], [74, 84], [50, 68], [26, 84], [35, 56], [12, 38], [40, 38], [50, 12]]}]),
    ("Heart", "Heart Shape", "இதயம்", "heart", [{"label": "1", "points": [[50, 84], [20, 56], [18, 30], [34, 18], [50, 32], [66, 18], [82, 30], [80, 56], [50, 84]]}]),
    ("Oval", "Oval Shape", "நீள்வட்டம்", "circle", [{"label": "1", "points": [[50, 12], [26, 28], [24, 50], [28, 74], [50, 88], [72, 74], [76, 50], [74, 28], [50, 12]]}]),
    ("Diamond", "Diamond Shape", "வைரம்", "star", [{"label": "1", "points": [[50, 14], [82, 50], [50, 86], [18, 50], [50, 14]]}]),
]

_PATTERN_TRACING = [
    ("Straight Line", "Trace straight lines", "நேர்க்கோடு", "line", [{"label": "1", "points": [[12, 32], [88, 32]]}, {"label": "2", "points": [[12, 68], [88, 68]]}]),
    ("Zigzag Line", "Follow mountain peaks", "மலைக் கோடு", "zigzag", [{"label": "1", "points": [[10, 72], [28, 26], [46, 72], [64, 26], [88, 72]]}]),
    ("Ocean Wave", "Trace gentle waves", "அலைக் கோடு", "wave", [{"label": "1", "points": [[10, 52], [22, 28], [34, 52], [48, 76], [62, 52], [74, 28], [88, 52]]}]),
    ("Rainbow Arch", "Trace curved arches", "வில் வளைவு", "rainbow", [{"label": "1", "points": [[14, 74], [30, 32], [50, 20], [70, 32], [86, 74]]}]),
    ("Castle Steps", "Trace step patterns", "படி வரிசை", "house", [{"label": "1", "points": [[12, 72], [30, 72], [30, 36], [52, 36], [52, 72], [72, 72], [72, 36], [88, 36]]}]),
    ("Spiral Shell", "Trace spinning loops", "சுழல் வடிவம்", "circle", [{"label": "1", "points": [[50, 50], [56, 42], [64, 52], [52, 66], [32, 58], [30, 32], [54, 18], [82, 36], [80, 72]]}]),
]

_SIMPLE_WORDS = [
    ("CAT", "Cat sits softly", "பூனை", "cat"),
    ("DOG", "Happy puppy runs", "நாய்", "dog"),
    ("SUN", "Bright morning sun", "சூரியன்", "sun"),
    ("TREE", "Green jungle tree", "மரம்", "tree"),
    ("STAR", "Shining night star", "நட்சத்திரம்", "star"),
    ("DINO", "Cute Dino friend", "டைனோசர்", "dino"),
    ("BOOK", "Open storybook", "புத்தகம்", "book"),
    ("FISH", "Blue river fish", "மீன்", "fish"),
    ("BIRD", "Little singing bird", "பறவை", "bird"),
    ("BALL", "Bouncy play ball", "பந்து", "ball"),
]


def _word_strokes(word: str) -> list[dict[str, Any]]:
    letters = list(word.upper())
    n = max(1, len(letters))
    strokes: list[dict[str, Any]] = []
    slot_w = 84.0 / n
    step_num = 1
    for idx, ch in enumerate(letters):
        base_x = 8.0 + idx * slot_w
        base_strokes = _GLYPH_STROKES_100.get(ch)
        if base_strokes:
            for st in base_strokes:
                pts = [[round(base_x + (p[0] / 100.0) * slot_w * 0.92, 1), p[1]] for p in st["points"]]
                strokes.append({"label": str(step_num), "points": pts})
                step_num += 1
        else:
            strokes.append({
                "label": str(step_num),
                "points": [[round(base_x + slot_w * 0.25, 1), 24], [round(base_x + slot_w * 0.75, 1), 76]],
            })
            step_num += 1
    return strokes


COLOURING_TEMPLATES_DATA: list[tuple[str, str, str, str, str, str]] = [
    # Rounds 1-5 matching approved visual order + remaining rounds 6-30
    ("draw_dino_happy", "dinosaurs", "Happy Baby Dino", "மகிழ்ச்சியான டைனோ", "Draw and colour a cute baby dino.", "dino_happy"),
    ("draw_dino_stego", "dinosaurs", "Spiky Stegosaurus", "முள் டைனோசர்", "Draw and colour the stegosaurus.", "dino_stego"),
    ("draw_animal_elephant", "animals", "Friendly Elephant", "யானை", "Draw and colour a friendly elephant.", "animal_elephant"),
    ("draw_animal_lion", "animals", "Brave Jungle Lion", "சிங்கம்", "Draw and colour a brave lion.", "animal_lion"),
    ("draw_animal_cat", "animals", "Playful Kitty Cat", "விளையாட்டு பூனை", "Draw and colour a playful kitten.", "animal_cat"),
    ("draw_dino_longneck", "dinosaurs", "Long-Neck Bronto", "நீண்ட கழுத்து டைனோ", "Tall dino reaching leafy treetops.", "dino_bronto"),
    # Birds (3)
    ("draw_bird_owl", "birds", "Wise Little Owl", "ஆந்தை", "Big-eyed owl perched on a branch", "bird_owl"),
    ("draw_bird_parrot", "birds", "Jungle Parrot", "பச்சைக் கிளி", "Tropical bird with spread tail feathers", "bird_parrot"),
    ("draw_bird_duck", "birds", "Pond Duckling", "குளம் வாத்து", "Cute duckling swimming on ripples", "bird_duck"),
    # Fruits (3)
    ("draw_fruit_apple", "fruits", "Juicy Red Apple", "ஆப்பிள்", "Fresh crisp apple with a green leaf", "fruit_apple"),
    ("draw_fruit_mango", "fruits", "Sweet Mango", "மாம்பழம்", "Golden mango with stem and leaf", "fruit_mango"),
    ("draw_fruit_pineapple", "fruits", "Sunny Pineapple", "அன்னாசிப்பழம்", "Crown-topped pineapple with diamond pattern", "fruit_pineapple"),
    # Flowers (3)
    ("draw_flower_sunflower", "flowers", "Bright Sunflower", "சூரியகாந்தி", "Round sunflower with layered petals", "flower_sunflower"),
    ("draw_flower_lotus", "flowers", "Sacred Lotus", "தாமரை மலர்", "Blooming lotus floating on water", "flower_lotus"),
    ("draw_flower_rose", "flowers", "Garden Rose", "ரோஜா மலர்", "Soft swirling petals with leaves", "flower_rose"),
    # Nature (3)
    ("draw_nature_tree", "nature", "Banyan Treehouse", "பெரிய மரம்", "Lush tree with clouds and hills", "nature_tree"),
    ("draw_nature_rainbow", "nature", "Sky Rainbow", "வானவில்", "Bright rainbow bridging two fluffy clouds", "nature_rainbow"),
    ("draw_nature_butterfly", "nature", "Monarch Butterfly", "வண்ணத்துப்பூச்சி", "Symmetrical patterned butterfly wings", "nature_butterfly"),
    # Vehicles (3)
    ("draw_vehicle_car", "vehicles", "Dino School Bus", "பள்ளிப் பேருந்து", "Cheerful car on an open road", "vehicle_car"),
    ("draw_vehicle_boat", "vehicles", "River Sailboat", "படகு", "Sailboat gliding over wavy water", "vehicle_boat"),
    ("draw_vehicle_rocket", "vehicles", "Space Rocket", "ராக்கெட்", "Starry rocket flying above planet rings", "vehicle_rocket"),
    # Shapes (3)
    ("draw_shape_castle", "shapes", "Geometric Castle", "வடிவ கோட்டை", "Castle built with squares and triangles", "shape_castle"),
    ("draw_shape_mandala", "shapes", "Star & Circle Mandala", "நட்சத்திர வட்டம்", "Fun closed geometric star regions", "shape_mandala"),
    ("draw_shape_robot", "shapes", "Friendly Shape Robot", "வடிவ ரோபோ", "Happy robot made from rectangles", "shape_robot"),
    # Alphabets (3)
    ("draw_alpha_a_apple", "alphabets", "Block Letter A", "எழுத்து A", "Big outline letter A with apple", "alpha_a"),
    ("draw_alpha_b_bee", "alphabets", "Block Letter B", "எழுத்து B", "Big outline letter B with balloon", "alpha_b"),
    ("draw_alpha_d_dino", "alphabets", "Block Letter D", "எழுத்து D", "Big outline letter D with mini dino", "alpha_d"),
    # Numbers (3)
    ("draw_num_1_candle", "numbers", "Number 1 Candle", "எண் 1", "Festive number 1 with star", "num_1"),
    ("draw_num_2_swan", "numbers", "Number 2 Swan", "எண் 2", "Curved number 2 floating smoothly", "num_2"),
    ("draw_num_5_crown", "numbers", "Number 5 Star Badge", "எண் 5", "Bold number 5 surrounded by stars", "num_5"),
]

LEARN_TO_DRAW_LESSONS: list[dict[str, Any]] = [
    {
        "code": "lesson_apple",
        "category": "fruits",
        "title": "Draw a Juicy Apple",
        "tamil_title": "ஆப்பிள் வரையலாம்",
        "template_key": "fruit_apple",
        "steps": [
            {"step": 1, "en": "Draw a soft heart-like round apple outline.", "ta": "ஆப்பிளின் வட்டமான வெளிப்புறத்தை வரையவும்.", "part": "body"},
            {"step": 2, "en": "Add the little brown stem at the top dip.", "ta": "மேலே சிறிய காம்பைச் சேர்க்கவும்.", "part": "stem"},
            {"step": 3, "en": "Sketch a cute curved leaf on the right.", "ta": "வலது பக்கம் அழகான இலையை வரையவும்.", "part": "leaf"},
            {"step": 4, "en": "Add a shiny highlight curve and fill with bright red!", "ta": "பளபளப்பான ஒளியும் சிவப்பு வண்ணமும் சேர்க்கவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_flower",
        "category": "flowers",
        "title": "Draw a Happy Flower",
        "tamil_title": "மலர் வரையலாம்",
        "template_key": "flower_sunflower",
        "steps": [
            {"step": 1, "en": "Draw a smiling circle in the center.", "ta": "நடுவில் ஒரு சிரிக்கும் வட்டம் வரையவும்.", "part": "center"},
            {"step": 2, "en": "Draw 6 round petals around the center.", "ta": "மையத்தைச் சுற்றி 6 இதழ்களை வரையவும்.", "part": "petals"},
            {"step": 3, "en": "Draw a straight green stem downward with two leaves.", "ta": "கீழே தண்டும் இரண்டு இலைகளும் வரையவும்.", "part": "stem"},
            {"step": 4, "en": "Colour the petals bright yellow or pink!", "ta": "இதழ்களுக்கு மஞ்சள் அல்லது இளஞ்சிவப்பு வண்ணம் தீட்டவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_house",
        "category": "shapes",
        "title": "Draw a Cozy House",
        "tamil_title": "வீடு வரையலாம்",
        "template_key": "shape_castle",
        "steps": [
            {"step": 1, "en": "Draw a big square for the walls.", "ta": "சுவர்களுக்காக ஒரு பெரிய சதுரம் வரையவும்.", "part": "walls"},
            {"step": 2, "en": "Place a large triangle roof on top.", "ta": "மேலே ஒரு முக்கோண கூரை வரையவும்.", "part": "roof"},
            {"step": 3, "en": "Add an arched wooden door and two windows.", "ta": "கதவு மற்றும் இரண்டு ஜன்னல்களைச் சேர்க்கவும்.", "part": "doors"},
            {"step": 4, "en": "Add a chimney and fill with cheerful colours!", "ta": "புகைபோக்கி சேர்த்து அழகாக வண்ணம் தீட்டவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_tree",
        "category": "nature",
        "title": "Draw a Jungle Tree",
        "tamil_title": "மரம் வரையலாம்",
        "template_key": "nature_tree",
        "steps": [
            {"step": 1, "en": "Draw two curved lines for the tree trunk.", "ta": "மரத் தண்டிற்கு இரண்டு கோடுகள் வரையவும்.", "part": "trunk"},
            {"step": 2, "en": "Draw fluffy cloud-like arches for leafy canopy.", "ta": "மேலே பசுமையான இலைக் கூட்டம் வரையவும்.", "part": "canopy"},
            {"step": 3, "en": "Add grass tufts at the base of the trunk.", "ta": "அடியில் சிறிய புற்களைச் சேர்க்கவும்.", "part": "grass"},
            {"step": 4, "en": "Colour the trunk brown and leaves emerald green!", "ta": "மரத்திற்கு பழுப்பு, பச்சை வண்ணம் இடவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_butterfly",
        "category": "nature",
        "title": "Draw a Butterfly",
        "tamil_title": "வண்ணத்துப்பூச்சி வரையலாம்",
        "template_key": "nature_butterfly",
        "steps": [
            {"step": 1, "en": "Draw a thin oval body with a round head.", "ta": "மெல்லிய உடலும் வட்டத் தலையும் வரையவும்.", "part": "body"},
            {"step": 2, "en": "Draw two large upper wings on left and right.", "ta": "இரு பக்கமும் பெரிய மேல் இறக்கைகளை வரையவும்.", "part": "upper_wings"},
            {"step": 3, "en": "Add two smaller lower wings and curly antennae.", "ta": "கீழ் இறக்கைகளும் உணர்கொம்புகளும் சேர்க்கவும்.", "part": "lower_wings"},
            {"step": 4, "en": "Decorate wings with circles and bright rainbow hues!", "ta": "இறக்கைகளில் வட்டங்கள் போட்டு வண்ணம் தீட்டவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_fish",
        "category": "animals",
        "title": "Draw a River Fish",
        "tamil_title": "மீன் வரையலாம்",
        "template_key": "bird_duck",
        "steps": [
            {"step": 1, "en": "Draw a smooth almond oval for the fish body.", "ta": "மீனின் உடலுக்கு நீள்வட்டம் வரையவும்.", "part": "body"},
            {"step": 2, "en": "Attach a curved triangle tail on the right.", "ta": "வலது புறம் வால் துடுப்பு சேர்க்கவும்.", "part": "tail"},
            {"step": 3, "en": "Draw top fin, eye, smile and small bubbles.", "ta": "கண், புன்னகை மற்றும் நீர்க்குமிழ்கள் வரையவும்.", "part": "details"},
            {"step": 4, "en": "Paint the scales sky blue and sunny orange!", "ta": "நீலம் மற்றும் ஆரஞ்சு வண்ணம் தீட்டவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_cat",
        "category": "animals",
        "title": "Draw a Cute Cat",
        "tamil_title": "பூனை வரையலாம்",
        "template_key": "animal_cat",
        "steps": [
            {"step": 1, "en": "Draw a round head with two pointed ears.", "ta": "இரண்டு காதுகளுடன் வட்டத் தலை வரையவும்.", "part": "head"},
            {"step": 2, "en": "Add big eyes, tiny nose, and 3 whiskers per side.", "ta": "கண்கள், மூக்கு மற்றும் மீசை வரையவும்.", "part": "face"},
            {"step": 3, "en": "Draw a sitting oval body and curly tail.", "ta": "உடலும் சுருண்ட வாலும் சேர்க்கவும்.", "part": "body"},
            {"step": 4, "en": "Colour your kitty cream, orange, or soft grey!", "ta": "பூனைக்கு அழகான வண்ணம் தீட்டவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_dinosaur",
        "category": "dinosaurs",
        "title": "Draw Baby Leo Dino",
        "tamil_title": "லியோ டைனோசர் வரையலாம்",
        "template_key": "dino_happy",
        "steps": [
            {"step": 1, "en": "Draw Leo's big friendly head and happy smile.", "ta": "லியோவின் அழகான தலையும் புன்னகையும் வரையவும்.", "part": "head"},
            {"step": 2, "en": "Connect his round belly and curved tail.", "ta": "வயிறு மற்றும் வால் பகுதியை இணைக்கவும்.", "part": "body"},
            {"step": 3, "en": "Add orange back spikes, little arms and legs.", "ta": "முதுகு முட்களும் கை கால்களும் வரையவும்.", "part": "spikes"},
            {"step": 4, "en": "Colour Leo bright leaf green with orange spikes!", "ta": "பச்சை மற்றும் ஆரஞ்சு வண்ணம் தீட்டி மகிழுங்கள்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_car",
        "category": "vehicles",
        "title": "Draw a Adventure Car",
        "tamil_title": "மகிழுந்து வரையலாம்",
        "template_key": "vehicle_car",
        "steps": [
            {"step": 1, "en": "Draw a long rounded base body.", "ta": "அடிப்பாக வளைவான உடலை வரையவும்.", "part": "body"},
            {"step": 2, "en": "Add a domed cabin top with two windows.", "ta": "மேலே கண்ணாடி ஜன்னல்கள் வரையவும்.", "part": "cabin"},
            {"step": 3, "en": "Draw two big round wheels and headlights.", "ta": "இரண்டு சக்கரங்களும் முகப்பு விளக்கும் சேர்க்கவும்.", "part": "wheels"},
            {"step": 4, "en": "Paint the car red, blue, or sunny yellow!", "ta": "உங்களுக்குப் பிடித்த வண்ணம் தீட்டவும்!", "part": "finish"},
        ],
    },
    {
        "code": "lesson_rainbow",
        "category": "nature",
        "title": "Draw a Rainbow Sky",
        "tamil_title": "வானவில் வரையலாம்",
        "template_key": "nature_rainbow",
        "steps": [
            {"step": 1, "en": "Draw two fluffy clouds at bottom left and right.", "ta": "இரு புறமும் பஞ்சு போன்ற மேகங்கள் வரையவும்.", "part": "clouds"},
            {"step": 2, "en": "Draw 5 parallel curved arches linking the clouds.", "ta": "மேகங்களை இணைக்கும் 5 வளைவுகள் வரையவும்.", "part": "arches"},
            {"step": 3, "en": "Add sparkling little stars in the sky.", "ta": "வானில் சிறிய நட்சத்திரங்கள் சேர்க்கவும்.", "part": "stars"},
            {"step": 4, "en": "Fill arches with red, orange, yellow, green, and blue!", "ta": "வானவில் வண்ணங்களை நிரப்பி மகிழுங்கள்!", "part": "finish"},
        ],
    },
]


def seed_draw_and_trace(db: Session) -> None:
    existing_tpl = {
        r[0] for r in db.execute(select(FunDrawingTemplate.code)).all()
    }
    order = 1
    for code, cat, title, ta, desc, svg_key in COLOURING_TEMPLATES_DATA:
        if code not in existing_tpl:
            db.add(
                FunDrawingTemplate(
                    code=code,
                    mode="colouring",
                    category=cat,
                    title=title,
                    tamil_title=ta,
                    description=desc,
                    svg_paths_json={"template_key": svg_key},
                    language="both",
                    class_min=1,
                    class_max=12,
                    sort_order=order,
                    is_published=True,
                )
            )
            existing_tpl.add(code)
        order += 1

    for lesson in LEARN_TO_DRAW_LESSONS:
        code = lesson["code"]
        if code not in existing_tpl:
            db.add(
                FunDrawingTemplate(
                    code=code,
                    mode="lesson",
                    category=lesson["category"],
                    title=lesson["title"],
                    tamil_title=lesson["tamil_title"],
                    description=lesson["steps"][0]["en"],
                    svg_paths_json={
                        "template_key": lesson["template_key"],
                        "steps": lesson["steps"],
                    },
                    language="both",
                    class_min=1,
                    class_max=12,
                    sort_order=order,
                    is_published=True,
                )
            )
            existing_tpl.add(code)
        order += 1

    existing_trace_rows = {
        r.code: r for r in db.execute(select(FunTracingItem)).scalars().all()
    }
    existing_trace = set(existing_trace_rows.keys())
    t_order = 1

    # 1. English Uppercase A-Z
    for ch, en_hint, ta_hint, ill in _ALPHA_WORDS:
        code = f"trace_upper_{ch.lower()}"
        up_guide = {"strokes": _GLYPH_STROKES_100.get(ch, []), "display_char": ch, "v": 3}
        if code not in existing_trace:
            db.add(
                FunTracingItem(
                    code=code,
                    category="uppercase",
                    label=ch,
                    word_hint=en_hint,
                    tamil_hint=ta_hint,
                    illustration_key=ill,
                    stroke_guides_json=up_guide,
                    difficulty=1,
                    language="en",
                    class_min=1,
                    class_max=12,
                    sort_order=t_order,
                    is_published=True,
                )
            )
            existing_trace.add(code)
        elif (existing_trace_rows[code].stroke_guides_json or {}).get("v") != 3:
            existing_trace_rows[code].stroke_guides_json = up_guide
        t_order += 1

    # 2. English Lowercase a-z
    for ch, en_hint, ta_hint, ill in _ALPHA_WORDS:
        lo = ch.lower()
        code = f"trace_lower_{lo}"
        lo_guide = {"strokes": _LOWERCASE_STROKES_100.get(lo, []), "display_char": lo, "v": 2}
        if code not in existing_trace:
            db.add(
                FunTracingItem(
                    code=code,
                    category="lowercase",
                    label=lo,
                    word_hint=f"{lo} - {en_hint.split('for ')[-1]}",
                    tamil_hint=ta_hint,
                    illustration_key=ill,
                    stroke_guides_json=lo_guide,
                    difficulty=1,
                    language="en",
                    class_min=1,
                    class_max=12,
                    sort_order=t_order,
                    is_published=True,
                )
            )
            existing_trace.add(code)
        elif (existing_trace_rows[code].stroke_guides_json or {}).get("v") != 2:
            existing_trace_rows[code].stroke_guides_json = lo_guide
        t_order += 1

    # 3. Tamil letters (authored multi-stroke directional vector paths with green start dots)
    for idx, (ch, hint_en, hint_ta, ill) in enumerate(_TAMIL_TRACING, start=1):
        code = f"trace_tamil_{idx:02d}"
        ta_guide = {
            "strokes": _TAMIL_STROKES_100.get(ch, []),
            "display_char": ch,
            "use_glyph_mask": False,
            "v": 3,
        }
        if code not in existing_trace:
            db.add(
                FunTracingItem(
                    code=code,
                    category="tamil",
                    label=ch,
                    word_hint=hint_en,
                    tamil_hint=hint_ta,
                    illustration_key=ill,
                    stroke_guides_json=ta_guide,
                    difficulty=2,
                    language="ta",
                    class_min=1,
                    class_max=12,
                    sort_order=t_order,
                    is_published=True,
                )
            )
            existing_trace.add(code)
        elif (existing_trace_rows[code].stroke_guides_json or {}).get("v") != 3:
            existing_trace_rows[code].stroke_guides_json = ta_guide
        t_order += 1

    # 4. Numbers 0-100
    for num in range(0, 101):
        code = f"trace_num_{num}"
        s_num = str(num)
        num_strokes = _GLYPH_STROKES_100[s_num] if len(s_num) == 1 else _word_strokes(s_num)
        num_guide = {"strokes": num_strokes, "display_char": s_num, "v": 3}
        if code not in existing_trace:
            db.add(
                FunTracingItem(
                    code=code,
                    category="numbers",
                    label=s_num,
                    word_hint=f"Number {s_num}",
                    tamil_hint=f"எண் {s_num}",
                    illustration_key="star" if num % 2 == 0 else "ball",
                    stroke_guides_json=num_guide,
                    difficulty=1 if num <= 20 else 2,
                    language="both",
                    class_min=1,
                    class_max=12,
                    sort_order=t_order,
                    is_published=True,
                )
            )
            existing_trace.add(code)
        elif (existing_trace_rows[code].stroke_guides_json or {}).get("v") != 3:
            existing_trace_rows[code].stroke_guides_json = num_guide
        t_order += 1

    # 5. Shapes
    for idx, (label, w_en, w_ta, ill, strokes) in enumerate(_SHAPE_TRACING, start=1):
        code = f"trace_shape_{idx:02d}"
        if code not in existing_trace:
            db.add(
                FunTracingItem(
                    code=code,
                    category="shapes",
                    label=label,
                    word_hint=w_en,
                    tamil_hint=w_ta,
                    illustration_key=ill,
                    stroke_guides_json={"strokes": strokes, "display_char": ""},
                    difficulty=1,
                    language="both",
                    class_min=1,
                    class_max=12,
                    sort_order=t_order,
                    is_published=True,
                )
            )
            existing_trace.add(code)
        t_order += 1

    # 6. Patterns
    for idx, (label, w_en, w_ta, ill, strokes) in enumerate(_PATTERN_TRACING, start=1):
        code = f"trace_pattern_{idx:02d}"
        if code not in existing_trace:
            db.add(
                FunTracingItem(
                    code=code,
                    category="patterns",
                    label=label,
                    word_hint=w_en,
                    tamil_hint=w_ta,
                    illustration_key=ill,
                    stroke_guides_json={"strokes": strokes, "display_char": ""},
                    difficulty=1,
                    language="both",
                    class_min=1,
                    class_max=12,
                    sort_order=t_order,
                    is_published=True,
                )
            )
            existing_trace.add(code)
        t_order += 1

    # 7. Words
    for idx, (word, w_en, w_ta, ill) in enumerate(_SIMPLE_WORDS, start=1):
        code = f"trace_word_{idx:02d}"
        if code not in existing_trace:
            db.add(
                FunTracingItem(
                    code=code,
                    category="words",
                    label=word,
                    word_hint=w_en,
                    tamil_hint=w_ta,
                    illustration_key=ill,
                    stroke_guides_json={"strokes": _word_strokes(word), "display_char": word},
                    difficulty=2,
                    language="en",
                    class_min=1,
                    class_max=12,
                    sort_order=t_order,
                    is_published=True,
                )
            )
            existing_trace.add(code)
        t_order += 1

    db.flush()
