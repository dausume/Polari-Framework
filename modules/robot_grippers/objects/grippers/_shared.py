"""@module robot_grippers.objects.grippers._shared: words the row classes share."""
YES_NO = ('yes', 'no')
#: where a hand's motor sits: in the hand itself (then the hand can leave the arm whole), or in the arm, its power coming through the wrist
DRIVE_PLACES = ('in-hand', 'in-arm', 'none')


def one_of(what, v, words):
    if v not in words:
        raise ValueError("%s '%s' is not one of %s" % (what, v, words))
    return v
