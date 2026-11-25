# Board definition table (FW-04, ANC-IF IF-P1-01), keyed by ID code.
import board_constants as K

# Faces of the tree cross
A_FRONT, B_FRONT, A_BACK, B_BACK = 0, 1, 2, 3
FACE_NAMES = ('A front', 'B front', 'A back', 'B back')

# Tree v1 pixel geometry, pixel n = Dn (1-based, chain order, TREE-02).
# (x, h, face): x = mm from the centre line, as seen looking at that face (+ = right);
# h = mm above the baseplate. Taken from tree/tree_a.kicad_pcb and tree/tree_b.kicad_pcb
# (centre line x = 150, base y = 183).
TREE_V1_GEOMETRY = (
    (-34, 24, B_FRONT), (-25, 37, B_FRONT), (-15, 41, B_FRONT), (-25, 56, B_FRONT), (-15, 91, B_FRONT),     # D1-D5
    (15, 91, B_FRONT), (24, 59, B_FRONT), (15, 41, B_FRONT), (25, 37, B_FRONT), (34, 24, B_FRONT),          # D6-D10
    (-34, 24, A_FRONT), (-20, 24, A_FRONT), (-24, 39, A_FRONT), (-24, 59, A_FRONT), (-15, 91, A_FRONT),     # D11-D15
    (0, 126, A_FRONT),                                                                                      # D16 star
    (15, 91, A_FRONT), (24, 59, A_FRONT), (24, 39, A_FRONT), (20, 24, A_FRONT), (34, 24, A_FRONT),          # D17-D21
    (26, 28, A_BACK), (17, 45, A_BACK), (17, 66, A_BACK), (11, 91, A_BACK),                                 # D22-D25
    (0, 126, A_BACK),                                                                                       # D26 star
    (-11, 91, A_BACK), (-17, 66, A_BACK), (-17, 45, A_BACK), (-26, 28, A_BACK),                             # D27-D30
    (26, 28, B_BACK), (21, 38, B_BACK), (19, 63, B_BACK), (11, 91, B_BACK),                                 # D31-D34
    (-11, 91, B_BACK), (-17, 66, B_BACK), (-21, 38, B_BACK), (-26, 28, B_BACK),                             # D35-D38
)

BOARDS = {
    'ID1': {
        'name': 'Tree v1',
        'profile': 1,
        'count': 38,
        'order': 'GRB',
        'ma_per_ch': K.LED_MA_PER_CH,
        'idle_ma': K.LED_IDLE_MA,
        'geometry': TREE_V1_GEOMETRY,
        'star': (15, 25),            # 0-based indices of pixels 16 and 26
        'height': 140,
    },
}


def get(code):
    return BOARDS.get(code)
