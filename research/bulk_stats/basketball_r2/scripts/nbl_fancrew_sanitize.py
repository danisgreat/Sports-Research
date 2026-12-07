import re
def sanitize(b):
    # rule 4: remove SuperCoach fantasy score ("sc") and player "ratings" by field name, values unseen
    b = re.sub(rb'(\\?"sc\\?":)-?[0-9.]+', rb'\1null', b)
    b = re.sub(rb'(\\?"ratings\\?":)\{[^{}]*\}', rb'\1null', b)
    return b

