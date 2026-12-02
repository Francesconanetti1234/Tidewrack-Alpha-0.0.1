#!/usr/bin/env python3
"""
TIDEWRACK - one day on Gannet Rock (terminal prototype).
Dawn: maintenance | Day: foraging against the tides | Dusk: chart table | Night: the watch.

Python 3.8+, standard library only.   Run:  python tidewrack.py
"""
import math
import random
import textwrap

DEBUG = False                      # True shows the hidden fatigue value
WRACK = (100, 200)                 # bearings (from the lighthouse) covered by the Wrack
LOG_FILE = "tidewrack_log.txt"     # your log book is saved here at the end of each day
DAY_HOURS = [8, 10, 12, 14, 16, 18]
NIGHT = ["22:00", "00:00", "02:00", "04:00", "05:30"]

LEVELS = {
    "1": ("Keeper", {"threat": 0.45, "fatigue": 0.7, "slack": 0.5, "hints": True, "markers": True}),
    "2": ("Warden", {"threat": 0.65, "fatigue": 1.0, "slack": 0.0, "hints": False, "markers": True}),
    "3": ("Wrecker", {"threat": 0.85, "fatigue": 1.3, "slack": -0.3, "hints": False, "markers": False}),
}

# name, turns it takes, highest tide (m) at which you can still row there
SPOTS = {
    "1": ("Rain barrels on the gallery", 1, None),
    "2": ("Gull Skerry (wreckage)", 2, 2.4),
    "3": ("Long Skerry (fishing)", 2, 2.4),
    "4": ("Haar Light outpost (needs a dead low)", 2, 1.0),
}

# ----------------------------------------------------------------- text pools
WRECK_FINDS = [
    "A ship's bell, no name on it. It rings once when you lift it, though the air is still.",
    "A sea chest of sodden letters. Every one is addressed to Gannet Rock.",
    "A brass key stamped with the lighthouse crest. It fits nothing you own.",
]
CLUES = [
    "Scratched in the doorframe: 'T.M. - 41 days.' Beneath it, in another hand: 'The tide is lying.'",
    "A torn log page, damp. One legible line: 'It is not the light that draws them. The light is what keeps the door shut.'",
    "A hand-ground lens no bigger than a dinner plate. The glass is warm, as if recently held.",
    "A bunk made with hospital corners. On the pillow, a supper plate. Half-eaten. Recently.",
]
EERIE = [
    "The horizon leans a degree to starboard, then thinks better of it.",
    "Under the hiss, someone says your name. You check the dial. Nothing.",
    "A cup of tea you do not remember making is cooling on the table.",
    "For a moment the beam seems to point back at you.",
]
ODD_ENTRIES = [
    "Do not trust the second light. I keep saying it. Why does nobody write it down?",
    "It answered me in my own voice. I wrote down what it said and then I burned the page.",
    "Lamp burned all night. Tank was dry. I wrote that last time too, didn't I?",
    "T.M. was right about the tide at the outpost.",
]
CALM_LINES = [
    "Timbers creak. Somewhere out there a buoy bell counts nothing at all.",
    "The sea is quiet, the way a held breath is quiet.",
    "Shingle shifts on the beach below. Only shingle, you think.",
]
REAL_SHIPS = [("MV Kittiwake", "coaster"), ("Trawler Maud Hartley", "trawler"),
              ("SS Corran Head", "steamer"), ("Trawler Brodie's Pride", "trawler"),
              ("MV Halcyon Bay", "coaster"), ("Lugger Annis Rowe", "fishing lugger")]
PORTS = ["Harrowgate", "Port Skellan", "Dunmarrow", "Kelder Quay"]
BITS = ["Visibility poor.", "Engine sweet.", "Glass is falling.", "Sea running short and ugly.", "Nothing to report."]
ECHOES = [
    ("SS Marguerite Hale", "This is the Marguerite Hale, collier. {b:03d} true, {r} miles. The new Marconi set "
     "is behaving beautifully and the Armistice flags are still up. Over."),
    ("Trawler Ardent Star", "Ardent Star here, {b:03d} true, {r} miles. Skipper says the new King will give it "
     "all up for an American. Ha! Do you have a chart? Over."),
    ("Brigantine Wyn Elowen", "Wyn Elowen, brigantine, reefed topsails, {b:03d} true, {r} miles. "
     "No engine, no wireless, I am afraid. Only a lamp. Over."),
]
IMPOSTOR = [
    "{n}: all well aboard. We see your light very clearly. It is closer than it was. Over.",
    "Gannet Rock, {n} here. Is it really necessary for the light to be so patient? Over.",
    "{n} on approach, bearing as stated. The second light is lovely tonight. Over.",
]
CHILD = ["Is the light on tonight? Daddy says to ask. Over.", "I can see it from here. It looks sad. Over."]


# ----------------------------------------------------------------- helpers
def say(text="", width=74, indent="  "):
    for para in str(text).split("\n"):
        if para.strip():
            print(textwrap.fill(para, width, initial_indent=indent, subsequent_indent=indent))
        else:
            print()


def header(title):
    print("\n" + "=" * 62 + f"\n  {title}\n" + "=" * 62)


def pause():
    input("\n  [Enter] ")


def ask(prompt, valid):
    valid = [str(v).lower() for v in valid]
    while True:
        a = input(f"  {prompt} ").strip().lower()
        if a in valid:
            return a
        print(f"  (choose: {', '.join(valid)})")


def ask_int(prompt, lo, hi):
    while True:
        a = input(f"  {prompt} ({lo}-{hi}) ").strip()
        if a.isdigit() and lo <= int(a) <= hi:
            return int(a)
        print("  (a number, please)")


def bar(v):
    v = max(0, min(100, v))
    n = round(v / 10)
    return "[" + "#" * n + "-" * (10 - n) + f"] {int(v):3d}%"


def cap(name):
    return name[0].upper() + name[1:]


def angle_diff(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def compass(b):
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int(((b + 22.5) % 360) // 45)]


class Ship:
    def __init__(self, letter, name, kind, bearing, rng, speed, inbound):
        self.letter, self.name, self.kind = letter, name, kind
        self.bearing, self.range, self.speed, self.inbound = bearing, rng, speed, inbound
        self.warned = self.sighted = self.misled = self.done = False

    @property
    def in_danger(self):
        return self.inbound and WRACK[0] <= self.bearing <= WRACK[1]


# ----------------------------------------------------------------- the game
class Game:
    def __init__(self, level):
        self.d = level
        self.day = 1
        self.fatigue = 15.0                       # hidden, 0-100
        self.sys = {"lens": 55, "wicks": 50, "generator": 60, "roof": 65, "door": 65}
        self.stock = {"food": 3, "water": 3, "fuel": 8, "scrap": 2}
        self.log = [(0, "", "Last entry, T.M.: 'Lamp lit. Tank dry. Lamp lit anyway.' "
                            "(Eleven pages follow. They have been torn out.)", "T.M.")]
        self.saved = self.lost = 0
        self.weather = "fog"
        self.clue_i = 0
        self.ships, self.calls = [], []

    # ---- small state helpers
    def tire(self, n):
        n = n * self.d["fatigue"] if n > 0 else n
        self.fatigue = max(0.0, min(100.0, self.fatigue + n))

    def eerie(self):
        if self.fatigue > 35 and random.random() < (self.fatigue - 35) / 100:
            say("\n" + random.choice(EERIE))

    def status_debug(self):
        if DEBUG:
            say(f"[debug] fatigue {self.fatigue:.0f}")

    # ---- log book (nothing is ever written for you)
    def write_log(self, phase):
        text = input("  Write your entry (blank to leave the page empty): ").strip()
        if text:
            self.log.append((self.day, phase, text, "me"))

    def read_log(self, phase):
        header("THE LOG BOOK")
        for day, ph, text, who in self.log:
            tag = {"T.M.": "Before you", "hint": "Hint"}.get(who, f"Day {day}, {ph}")
            say(f"[{tag}] {text}")
        if self.fatigue > 45 and random.random() < 0.3:
            odd = random.choice(ODD_ENTRIES)
            self.log.append((self.day, phase, odd, "me"))
            say("\nA new entry at the bottom of the page, in your handwriting. You do not remember writing it:")
            say(f'"{odd}"')

    def save_log(self):
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            for day, ph, text, who in self.log:
                f.write(f"[Day {day} {ph} {who}] {text}\n")

    # ================================================================ DAWN
    def dawn(self):
        header(f"DAY {self.day} - DAWN: MAINTENANCE")
        self.weather = "fog" if self.day == 1 else random.choice(["clear", "fog", "rain", "fog"])
        if self.day == 1:
            say("You are Ines Calloway, keeper of Gannet Rock. Your predecessor vanished three weeks "
                "ago, leaving a half-eaten supper, a log book with eleven pages torn out, and a lamp "
                "that still burns every night with an empty tank. Nobody has written anything down "
                "since. That is now your job.")
        say({"clear": "Thin light. The sea is flat and suspicious.",
             "fog": "Fog sits on the Reach like a lid.",
             "rain": "Rain walks across the water in grey curtains."}[self.weather])
        ap = 3 if self.fatigue > 60 else 4
        tasks = {"1": ("Clean the lens", "lens", 35, 0), "2": ("Trim the wicks", "wicks", 35, 0),
                 "3": ("Service the generator (1 scrap)", "generator", 30, 1),
                 "4": ("Patch storm damage on the roof (1 scrap)", "roof", 35, 1),
                 "5": ("Mend the door (1 scrap)", "door", 30, 1)}
        while ap > 0:
            print(f"\n  Work left this morning: {ap}    Scrap: {self.stock['scrap']}")
            for k, (label, key, _, _) in tasks.items():
                print(f"   {k}) {label:<44}{bar(self.sys[key])}")
            print("   l) Write in the log   r) Read the log   d) Done for the morning")
            c = ask(">", list(tasks) + ["l", "r", "d"])
            if c == "d":
                break
            if c == "l":
                self.write_log("dawn")
            elif c == "r":
                self.read_log("dawn")
            else:
                label, key, amount, cost = tasks[c]
                if self.stock["scrap"] < cost:
                    say("You have no scrap to spare for that.")
                    continue
                self.stock["scrap"] -= cost
                self.sys[key] = min(100, self.sys[key] + amount)
                ap -= 1
                say(f"{label}. Done.")
        self.status_debug()

    # ================================================================ DAY
    def tide(self, hour):
        t = (self.day - 1) * 24 + hour
        spring = 1.7 + 0.4 * math.sin(2 * math.pi * self.day / 14.8)     # springs and neaps
        return 2.0 + spring * math.sin(2 * math.pi * t / 12.42 + 4.0)

    def show_tides(self, now=0):
        print("\n  TIDE BOARD (metres above the skerry shingle)")
        for i, hr in enumerate(DAY_HOURS):
            h = self.tide(hr)
            word = "LOW " if h <= 1.2 else ("MID " if h <= 2.6 else "HIGH")
            print(f"   {'>' if i == now else ' '} {hr:02d}:00  {word} {'#' * max(0, round(h * 3)):<13} {h:4.1f}")

    def day_phase(self):
        header(f"DAY {self.day} - FORAGING AND SALVAGE")
        self.show_tides()
        slot = 0
        while slot < len(DAY_HOURS):
            print(f"\n  It is {DAY_HOURS[slot]:02d}:00. Daylight left: {len(DAY_HOURS) - slot} slot(s) of two hours.")
            for k, (label, cost, _) in SPOTS.items():
                print(f"   {k}) {label} [{cost} slot{'s' if cost > 1 else ''}]")
            print("   5) Rest in the keeper's cottage [1 slot]   6) Read the tide board")
            print("   7) Write in the log   8) Read the log   9) Go back and wait for dusk")
            c = ask(">", list("123456789"))
            if c in SPOTS:
                slot += self.trip(c, slot)
            elif c == "5":
                self.tire(-6)
                slot += 1
                say("You sit by the stove and let the hour pass. It helps a little.")
            elif c == "6":
                self.show_tides(slot)
            elif c == "7":
                self.write_log("day")
            elif c == "8":
                self.read_log("day")
            else:
                break
        self.status_debug()

    def trip(self, key, slot):
        label, cost, limit = SPOTS[key]
        if cost > len(DAY_HOURS) - slot:
            say("Not enough daylight left for that.")
            return 0
        if limit is None:
            n = 3 if self.weather == "rain" else 1
            self.stock["water"] += n
            say(f"You empty the barrels into the cistern: +{n} water.")
            return 1
        limit += self.d["slack"]
        bad = [i for i in range(slot, slot + cost) if self.tide(DAY_HOURS[i]) > limit]
        if bad and bad[0] == slot:
            say("The surf is far too heavy to launch. Wait for the water to drop.")
            return 0
        stranded = bool(bad)
        if stranded:
            say(f"The window closes at {DAY_HOURS[bad[0]]:02d}:00. You would not make it back before the tide.")
            if ask("Go anyway? (y/n)", ["y", "n"]) == "n":
                return 0
        say(f"You row out to {label}...")
        self.tire(3)
        text = self.loot(key, 0.5 if stranded else 1.0)
        say(text)
        if stranded:
            say("The water comes up round the rock. You sit on the skerry for hours, soaked and "
                "furious, and row home at dusk.")
            self.tire(12)
            return len(DAY_HOURS) - slot
        return cost

    def loot(self, key, scale):
        s = self.stock
        if key == "2":
            n = max(0, round(random.randint(1, 3) * scale))
            s["scrap"] += n
            txt = f"You salvage {n} scrap from the wreckage."
            if random.random() < 0.4 * scale:
                s["fuel"] += 1
                txt += " One sealed can of fuel, still good."
            if random.random() < 0.5 * scale:
                txt += "\n" + random.choice(WRECK_FINDS)
            return txt
        if key == "3":
            n = max(0, round(random.randint(1, 3) * scale))
            s["food"] += n
            return f"The lines come up heavy: +{n} food." if n else "You catch nothing but weed."
        n = max(1, round(random.randint(1, 3) * scale))
        s["fuel"] += n
        s["scrap"] += 1
        clue = CLUES[self.clue_i % len(CLUES)]
        self.clue_i += 1
        return f"Behind a rock door that only shows at dead low: +{n} fuel, +1 scrap.\n{clue}"

    # ================================================================ DUSK
    def make_ships(self):
        names = random.sample(REAL_SHIPS, random.randint(3, 4))
        self.ships = []
        for i, (name, kind) in enumerate(names):
            danger_arc = random.random() < 0.65
            bearing = random.randint(*WRACK) if danger_arc else random.choice(list(range(10, 90)) + list(range(215, 350)))
            self.ships.append(Ship("ABCDEF"[i], name, kind, bearing, random.randint(8, 12),
                                   random.choice([2, 3]), random.random() < 0.7))
        for s in self.ships[:2]:                  # guarantee at least two real dangers
            s.inbound, s.bearing = True, random.randint(WRACK[0] + 8, WRACK[1] - 8)
        near = random.choice([s for s in self.ships if s.in_danger])
        self.false_b = (near.bearing + random.randint(-30, 30)) % 360     # tonight's Drowned Light

        calls = []
        for s in self.ships:
            course = (s.bearing + 180 + random.randint(-10, 10)) % 360 if s.inbound else (s.bearing + random.randint(-10, 10)) % 360
            way = f"bound in through the Reach for {random.choice(PORTS)}" if s.inbound else f"outbound from the Reach for {random.choice(PORTS)}"
            calls.append({"kind": "real", "ship": s, "name": s.name, "b": s.bearing, "r": s.range,
                          "text": f"Gannet Rock, Gannet Rock, this is {s.name}, {s.kind}. {s.bearing:03d} true, "
                                  f"{s.range} miles. Course {course:03d}, {way}. {random.choice(BITS)} Over."})
        for name, line in random.sample(ECHOES, random.randint(1, 2)):
            b, r = random.randint(60, 240), random.randint(5, 11)
            calls.append({"kind": "echo", "name": name, "b": b, "r": r, "text": line.format(b=b, r=r)})
        if random.random() < 0.75:                # something copying a real ship's name
            tgt = random.choice(self.ships)
            b = (tgt.bearing + random.choice([-1, 1]) * random.randint(25, 50)) % 360
            r = max(4, min(13, tgt.range + random.randint(-2, 3)))
            calls.append({"kind": "impostor", "name": tgt.name, "b": b, "r": r,
                          "text": f'{tgt.name}, {b:03d} true, {r} miles. ' + random.choice(IMPOSTOR).format(n=tgt.name)})
        random.shuffle(calls)
        minute = random.randint(2, 8)
        for i, c in enumerate(calls, 1):
            c["id"], c["time"] = i, f"20:{minute:02d}"
            minute += random.randint(3, 9)
        calls.append({"id": len(calls) + 1, "kind": "child", "name": "", "b": 0, "r": 0, "time": "20:59",
                      "text": "(a very small voice, very close, no call sign) " + random.choice(CHILD)})
        self.calls = calls

    def readings(self):
        """What the radar shows. Fatigue makes the picture drift."""
        j = self.fatigue / 15
        out = [(s.letter, round((s.bearing + random.uniform(-j, j)) % 360), round(max(0.5, s.range + random.uniform(-j / 4, j / 4)), 1))
               for s in self.ships if not s.done]
        if random.random() < max(0.0, (self.fatigue - 40) / 150):
            out.append(("X", random.randint(0, 359), random.randint(4, 12)))      # a blip that is not there
        return out

    def show_radio(self):
        print("\n  RADIO LOG")
        for c in self.calls:
            say(f"{c['id']}. {c['time']}  \"{c['text']}\"")
        self.eerie()

    def show_radar(self):
        print("\n  RADAR (bearing true, range in miles)")
        for letter, b, r in self.readings():
            print(f"   {letter}  {b:03d}  {r:4.1f}")

    def draw_chart(self, plotted):
        W, H, sx, sy = 49, 25, 1.7, 0.85
        cx, cy = W // 2, H // 2
        grid = [[" "] * W for _ in range(H)]
        if self.d["markers"]:                     # the Wrack is only shaded when markers are on
            for y in range(H):
                for x in range(W):
                    mx, my = (x - cx) / sx, (cy - y) / sy
                    b, rng = math.degrees(math.atan2(mx, my)) % 360, math.hypot(mx, my)
                    if WRACK[0] <= b <= WRACK[1] and 2 < rng <= 14 and (x + y) % 3 == 0:
                        grid[y][x] = "~"
        grid[cy][cx] = "^"

        def put(x, y, ch):
            if 0 <= x < W and 0 <= y < H:
                grid[y][x] = ch
        for letter, b, r in self.readings():
            put(cx + round(r * math.sin(math.radians(b)) * sx), cy - round(r * math.cos(math.radians(b)) * sy), letter)
        for c in self.calls:
            if c["id"] in plotted:
                x = cx + round(c["r"] * math.sin(math.radians(c["b"])) * sx)
                y = cy - round(c["r"] * math.cos(math.radians(c["b"])) * sy)
                if 0 <= y < H and 0 <= x < W and grid[y][x].isalpha():
                    x += 1
                put(x, y, str(c["id"]))
        print("\n  " + " " * (cx - 1) + "N")
        for row in grid:
            print("  |" + "".join(row) + "|")
        print("  ^ you   letters: radar blips   digits: calls you plotted" + ("   ~ the Wrack" if self.d["markers"] else ""))

    def dusk(self):
        header(f"DAY {self.day} - DUSK: THE CHART TABLE")
        self.make_ships()
        self.warnings, self.child_done, self.boost = 2, False, False
        if self.d["hints"] and self.day == 1:
            self.log.append((0, "", "A real ship always has a blip on the radar. A voice with no blip is not a ship.", "hint"))
            self.log.append((0, "", "Only a narrow beam reaches far enough to burn off a false light.", "hint"))
        say(f"The calls come in with the dark. You have power for {self.warnings} warnings tonight. "
            "Decide who is real, who is in danger, and who you can reach.")
        plotted = set()
        while True:
            print(f"\n   1) Read the radio log   2) Radar readings   3) Look at the chart")
            print(f"   4) Plot a call on the chart   5) Transmit a warning ({self.warnings} left)")
            print("   6) Answer the child (free)   7) Write in the log   8) Read the log   9) Finish and go up to the lamp")
            c = ask(">", list("123456789"))
            if c == "1":
                self.show_radio()
            elif c == "2":
                self.show_radar()
            elif c == "3":
                self.draw_chart(plotted)
            elif c == "4":
                plotted.add(ask_int("Which call?", 1, len(self.calls)))
                say("Plotted.")
            elif c == "5":
                self.warn()
            elif c == "6":
                self.answer_child()
            elif c == "7":
                self.write_log("dusk")
            elif c == "8":
                self.read_log("dusk")
            else:
                break
        self.status_debug()

    def warn(self):
        if self.warnings <= 0:
            say("The transmitter valves are cooling. No more tonight.")
            return
        c = self.calls[ask_int("Warn which call?", 1, len(self.calls)) - 1]
        if c["kind"] == "child":
            say("Nobody to warn. You can only answer her.")
            return
        self.warnings -= 1
        if c["kind"] == "real":
            c["ship"].warned = True
            say(f"You raise {c['name']}. The reply is brisk and grateful. They will stand off the Wrack if they can.")
        elif c["kind"] == "echo":
            say("Static. Then, very faintly, someone saying 'thank you' in a voice like paper.")
            self.tire(8)
        else:
            say("The reply is word-perfect, and arrives half a second late. Something, somewhere, is pleased.")
            self.tire(10)
            self.boost = True

    def answer_child(self):
        if self.child_done:
            say("The line is empty. Only the hiss.")
            return
        self.child_done = True
        hint = f"The second light will come from the {compass(self.false_b)} tonight. Don't look at it. It's only pretending."
        say(f'"{hint}" Then the line clicks, gently, like a door being closed by someone careful.')
        self.tire(-4)

    # ================================================================ NIGHT
    def lamp_working(self):
        return self.dark == 0 and (self.power or self.sys["wicks"] >= 40)

    def beam(self):
        lf = 0.6 + 0.4 * self.sys["lens"] / 100
        reach, arc = (6, 100) if self.lamp["wide"] else (12, 24)
        return reach * lf * (1 if self.power else 0.55), arc

    def night(self):
        header(f"DAY {self.day} - NIGHT: THE WATCH")
        self.lamp = {"b": 150, "wide": False}
        self.power, self.asleep, self.slept, self.dark = True, False, False, 0
        self.drowned = self.hollows = self.pending = None
        self.drowned_done = self.storm_now = False
        self.stormed = False
        for i, clock in enumerate(NIGHT):
            self.watch_turn(i, clock)
        self.first_light()

    def roll_event(self):
        t = self.d["threat"]
        w = {"calm": 6 * (1 - t) / 0.35,
             "drowned": 0 if (self.drowned or self.drowned_done) else 3 * t / 0.65,
             "hollows": 0 if self.hollows else (2 * t / 0.65) * (1.6 if self.weather == "fog" else 1),
             "quiet": 2 * t / 0.65, "distress": 2, "storm": 1 + (2 if self.weather == "rain" else 0)}
        return random.choices(list(w), list(w.values()))[0]

    def announce(self, ev):
        self.pending, self.storm_now = None, False
        if ev == "calm":
            say(random.choice(CALM_LINES))
            self.eerie()
        elif ev == "drowned":
            self.drowned, self.drowned_done = {"b": self.false_b, "left": 2}, True
            say(f"A second beam stands on the water, about {round(self.false_b, -1) % 360:03.0f} degrees, where no beam "
                "should be. It moves when yours moves, but a little late.")
        elif ev == "hollows":
            self.hollows = {"b": random.randint(200, 290), "dist": 3}
            say(f"The fog thickens. Pale, salt-crusted shapes stand up in the shallows to the "
                f"{compass(self.hollows['b'])}. They are slow. They are listening.")
        elif ev == "quiet":
            say("\n  [ T H E   Q U I E T ]\n  The wind stops. The sea stops. The engine stops. Anything you do aloud will be heard.")
        elif ev == "storm":
            self.storm_now = self.stormed = True
            self.sys["roof"] = max(0, self.sys["roof"] - 12)
            say("A squall hits the tower. Water runs down the lamp-room stairs.")
            if self.sys["roof"] < 40 and self.stock["fuel"] > 0:
                self.stock["fuel"] -= 1
                say("The leaking roof spoils a can of fuel.")
        elif ev == "distress":
            real = random.random() < 0.55
            if real:
                letter = "GHIJK"[len([s for s in self.ships if s.letter in "GHIJK"])]
                ship = Ship(letter, "a small fishing boat", "boat", random.randint(*WRACK), 5, 2, True)
                self.ships.append(ship)
                text = f"Mayday, engine drowned, {ship.bearing:03d} true, {ship.range} miles, drifting onto the Wrack. Over."
            else:
                ship = None
                text = "Mayday, mayday, taking water off Dunmarrow Pier. Is the old channel still dredged? Over."
            self.pending = {"real": real, "ship": ship}
            say(f'The radio crackles: "{text}"')

    def turn_status(self, readings):
        ok = self.lamp_working()
        reach, arc = self.beam()
        if ok:
            lamp = f"{'wide' if self.lamp['wide'] else 'narrow'} beam at {self.lamp['b']:03d} ({compass(self.lamp['b'])}), reach {reach:.0f} mi"
            if not self.power:
                lamp += " [wick lamp]"
        else:
            lamp = "OUT"
        print(f"\n  Lamp: {lamp}   Fuel: {self.stock['fuel']}   Door: {int(self.sys['door'])}%")
        print("  Radar: " + ("   ".join(f"{l} {b:03d}/{r}mi" for l, b, r in readings) or "empty"))
        self.status_debug()

    def watch_turn(self, i, clock):
        print(f"\n--- {clock} " + "-" * 40)
        if self.fatigue >= 100 and not self.asleep:
            say("Your legs fold under you. You are asleep before you reach the floor.")
            self.asleep, self.slept, self.fatigue = True, True, 55
        ev = "calm" if i == 0 else self.roll_event()
        if i == 1 and self.boost and not self.drowned_done:
            ev = "drowned"
        self.announce(ev)
        quiet = ev == "quiet"
        act = {"horn": False, "bar": False, "noise": False}
        if self.asleep:
            say("(You are asleep. The lamp stays as you left it.)")
        else:
            readings = self.readings()
            self.turn_status(readings)
            act = self.turn_menu(quiet, readings)
        self.resolve(act, quiet)

    def adjust_lamp(self, readings):
        raw = input("  Aim at (bearing 0-359, or a radar letter): ").strip().upper()
        if raw.isdigit():
            b = int(raw) % 360
        else:
            hit = [r for r in readings if r[0] == raw]
            if not hit:
                say("The lamp stays where it is.")
                return
            b = hit[0][1]
        wide = ask("Beam: (n)arrow, long reach, thin arc / (w)ide, short reach, broad arc?", ["n", "w"]) == "w"
        self.lamp = {"b": b, "wide": wide}
        say("The lamp-room floor hums as the mechanism turns.")

    def turn_menu(self, quiet, readings):
        act = {"horn": False, "bar": False, "noise": False}
        while True:
            print("   1) Adjust the lamp (free)   2) Sound the foghorn   3) Restart the generator")
            print("   4) Bar the door   5) Answer the distress call   6) Write in the log   7) Read the log")
            print("   8) Watch and wait   9) Go to bed (sleep through the rest of the night)")
            c = ask(">", list("123456789"))
            if c == "1":
                self.adjust_lamp(readings)
            elif c == "2":
                act["horn"] = act["noise"] = True
                say("The foghorn bellows across the Reach.")
                return act
            elif c == "3":
                if self.power:
                    say("The generator is running fine.")
                    continue
                act["noise"] = True
                if random.random() < min(0.95, self.sys["generator"] / 100 + 0.2):
                    self.power = True
                    say("Choke, prime, crank. The generator catches and the lamp swells back to full power.")
                else:
                    say("You crank until your arm shakes. It will not catch.")
                return act
            elif c == "4":
                act["bar"] = True
                self.sys["door"] = min(100, self.sys["door"] + 20)
                say("You drag the sea chest against the door in near silence.")
                return act
            elif c == "5":
                if not self.pending:
                    say("There is no distress call.")
                    continue
                act["noise"] = True
                if self.pending["real"]:
                    self.pending["ship"].warned = True
                    say("You talk them in on the radio, as calmly as you can. Keep your lamp on them.")
                else:
                    say("They thank you, three times, in the same words. Something is wrong with the voice. "
                        "You have lost an hour.")
                    self.tire(10)
                self.pending = None
                return act
            elif c == "6":
                self.write_log("night")
            elif c == "7":
                self.read_log("night")
            elif c == "8":
                return act
            elif ask("Sleep now? The lamp keeps its setting but no one will mind it. (y/n)", ["y", "n"]) == "y":
                self.asleep = self.slept = True
                self.tire(-45)
                say("You go below and sleep like the drowned.")
                return act

    def resolve(self, act, quiet):
        if quiet and act["noise"]:
            say("Something in the deep answers. It is very large, and very interested.")
            self.tire(12)
            self.sys["door"] = max(0, self.sys["door"] - 15)
        if self.power:
            if self.stock["fuel"] > 0:
                self.stock["fuel"] -= 1
            else:
                say("The gauge reads empty. The lamp burns anyway. You decide not to think about that.")
                self.tire(5)
            if random.random() < (100 - self.sys["generator"]) / 100 * 0.45 + (0.25 if self.storm_now else 0):
                self.power = False
                say("The generator coughs, shudders and dies. " +
                    ("A smaller, yellower wick flame takes over." if self.sys["wicks"] >= 40 else "The light is out."))
        working = self.lamp_working()
        reach, arc = self.beam()
        if self.drowned and working and not self.lamp["wide"] and angle_diff(self.lamp["b"], self.drowned["b"]) <= arc / 2:
            say("Your beam finds the second light. It flinches, and goes out. You feel watched.")
            self.drowned = None
            self.tire(4)
        for s in [s for s in self.ships if not s.done]:
            s.range -= s.speed
            lit = working and angle_diff(s.bearing, self.lamp["b"]) <= arc / 2 and s.range <= reach
            if lit:
                s.sighted, s.misled = True, False
            elif self.drowned and s.range <= 9 and angle_diff(s.bearing, self.drowned["b"]) <= 45 \
                    and (not s.warned or random.random() < 0.35):
                s.misled = True
            if act["horn"] and s.range <= 8:
                s.warned = True
            if s.range <= 2:
                self.arrive(s)
        self.hollows_turn(act, working, arc)
        if self.drowned:
            self.drowned["left"] -= 1
            if self.drowned["left"] <= 0:
                self.drowned = None
                say("The second light gutters out, satisfied.")
        self.dark = max(0, self.dark - 1)

    def arrive(self, s):
        s.done = True
        if not s.in_danger:
            say(f"{cap(s.name)} slides past, well clear of the Wrack, and out of your world.")
        elif s.misled:
            self.lost += 1
            say(f"{cap(s.name)} turns toward the false light. You hear her whistle once. Then not.")
        elif s.sighted or (s.warned and random.random() < 0.85):
            self.saved += 1
            say(f"{cap(s.name)} swings hard away from the rocks and is gone into the fog. Saved.")
        else:
            self.lost += 1
            say(f"{cap(s.name)} never saw you in time. You hear her whistle once. Then not.")

    def hollows_turn(self, act, working, arc):
        h = self.hollows
        if not h:
            return
        if working and self.lamp["wide"] and angle_diff(self.lamp["b"], h["b"]) <= arc / 2:
            h["dist"] += 1
            say("The wide beam sweeps the shallows. The figures stagger back from it.")
            if h["dist"] > 4:
                self.hollows = None
                say("They sink back into the water and are gone.")
            return
        h["dist"] -= 1 + (1 if act["noise"] else 0) - (1 if act["bar"] else 0)
        if h["dist"] > 0:
            say("Wet footfalls on the shingle, coming nearer.")
            return
        self.sys["door"] -= 35
        say("Something heavy and wet leans on the door.")
        if self.sys["door"] <= 0:
            say("The door gives. You flee to the lamp room, shaking, and the light goes dark while you hide.")
            self.sys["door"], self.dark, h["dist"] = 25, 1, 3
            self.tire(20)
        else:
            h["dist"] = 1

    # ================================================================ MORNING AFTER
    def first_light(self):
        header("FIRST LIGHT")
        for s in [s for s in self.ships if not s.done]:
            say(f"{cap(s.name)} is still at sea, {s.range:.0f} miles out. You will not know until tomorrow.")
        if not self.slept:
            self.tire(14)
        wear = {"lens": random.randint(8, 14), "wicks": random.randint(6, 12),
                "generator": random.randint(10, 18) + (8 if self.stormed else 0), "roof": random.randint(0, 8)}
        for k, v in wear.items():
            self.sys[k] = max(0, self.sys[k] - v)
        say("Overnight, salt and vibration eat at everything you did not tend.")

    def end_of_day(self):
        header(f"END OF DAY {self.day}")
        for item, label in (("food", "You go hungry."), ("water", "You go thirsty.")):
            if self.stock[item] > 0:
                self.stock[item] -= 1
            else:
                say(label)
                self.tire(10)
        say(f"Ships saved: {self.saved}   Ships lost: {self.lost}")
        print("  Stock: " + "   ".join(f"{k} {v}" for k, v in self.stock.items()))
        print("  Systems: " + "   ".join(f"{k} {int(v)}%" for k, v in self.sys.items()))
        self.save_log()
        say(f"Your log book has been copied to {LOG_FILE}.")


def main():
    print(r"""
   _____ ___ ____  _______        ______      _    ____ _  __
  |_   _|_ _|  _ \| ____\ \      / /  _ \    / \  / ___| |/ /
    | |  | || | | |  _|  \ \ /\ / /| |_) |  / _ \| |   | ' /
    | |  | || |_| | |___  \ V  V / |  _ <  / ___ \ |___| . \
    |_| |___|____/|_____|  \_/\_/  |_| \_\/_/   \_\____|_|\_\
                 The Skerrow Reach, 1953
""")
    for k, (name, _) in LEVELS.items():
        print(f"   {k}) {name}")
    level = LEVELS[ask("Difficulty (2 is the intended experience):", list(LEVELS))][1]
    game = Game(level)
    try:
        while True:
            game.dawn()
            game.day_phase()
            game.dusk()
            game.night()
            game.end_of_day()
            if ask("Face another day? (y/n)", ["y", "n"]) == "n":
                break
            game.day += 1
    except (KeyboardInterrupt, EOFError):
        print()
    game.save_log()
    say("The sea keeps what it keeps. Goodnight, keeper.")


if __name__ == "__main__":
    main()
