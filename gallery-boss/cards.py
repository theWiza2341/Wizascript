"""
Gallery boss: cards from the Wizascript Card Gallery, made into working Deltacards content.

Each card here is a player's gallery card (their name, stats, art and text), implemented by Claude
from the text. GALLERY maps "<post>:<part>" (the gallery's ids) to the content id below; NOTES says
where an effect had to be read one way or simplified. build.py turns this into pool.json (the
registry of what's built) with each card's fingerprint. Docs: claude/boss-gallery.md.

Art: CustomImage("art/<post>-<n>.png") is fetched from the gallery branch when the fight starts.
"""
import json as _json
import re as _re
from deltacards.dsl.api import *
from deltacards.dsl.values import AttrValue
from deltacards.engine.modifiers import CostLayer, DamageLayer, IntModifier, ModKind, StatLayer
from deltacards.model.snapshots import MonsterSnapshot

G = 7_100_000          # content ids: G + n (cards), enchantments by name
Z = "​"           # zero-width marker for a second card with the same name (stripped on the page)

# ---------------------------------------------------------------- ids (stable: never reuse a number)
# Retired (their gallery posts were deleted, 2026-12-14): 26 Rainy Kid, 27 Pusher Flower, 28 Wireframe Queen, 30 Super Nubert, 31 Justice Axe, 32 Bouncing Shell, 33 Hacker, 35 Pixel Friend, 38 Horse Ralsei, 39 MTT Chainsaw, 44 Micro Castle. Never reuse these numbers.
# Retired 2026-12-30 (deleted posts): 135 Documents, 210 Casual Susie, 211 Regret.
IDS = {
    # key        id        name
    "10f:0": (G + 1, "Garden Fox"),
    "10e:0": (G + 2, "Netskie"),
    "10j:0": (G + 3, "Fortune Catti"),
    "10k:1": (G + 4, "Honey Cooler"),
    "10k:2": (G + 5, "Honeybear"),
    "11o:0": (G + 6, "Aqua's Danmaku"),
    "11o:1": (G + 7, "Aqua Kris"),
    "11z:0": (G + 8, "Shop Rouxls"),
    "11z:1": (G + 9, "Dainty Scarf"),
    "11z:2": (G + 10, "Brave Axe"),
    "120:0": (G + 11, "Coder Dog"),
    "126:0": (G + 12, "Virus"),
    "127:0": (G + 13, "Handsome Lancer"),
    "136:0": (G + 14, "Old Man"),
    "135:0": (G + 15, "Kangarufus"),
    "134:0": (G + 16, "Bubble Lad"),
    "131:0": (G + 17, "Mr. Cursor"),
    "130:0": (G + 18, "Kanako"),
    "12z:0": (G + 19, "Color Switch"),
    "12x:0": (G + 20, "Furnace"),
    "12w:0": (G + 21, "Sound of Justice"),
    "132:0": (G + 22, "Steamworks Clock"),
    "13b:0": (G + 23, "Undyne's House"),
    "13b:1": (G + 24, "Burning House"),
    "15a:0": (G + 25, "Dog Statue"),
    "169:0": (G + 29, "Farmer Shi"),
    "16g:0": (G + 34, "Broken Axis"),
    "16n:0": (G + 36, "Tree Graffiti"),
    "16p:0": (G + 37, "Giant Hand"),
    "17g:0": (G + 40, "Singer Pink"),
    "17g:1": (G + 41, "Cheering Dummy"),
    "16x:0": (G + 42, "Red"),
    "16x:1": (G + 43, "Sawblade"),
    "16z:0": (G + 45, "Shambling Miner"),
    "170:0": (G + 46, "Twirl Flower"),
    "171:0": (G + 47, "Chef Ralsei"),
    "17r:0": (G + 48, "Prophecy Panel"),
    "10m:0": (G + 49, "Jail Handcuff"),
    "10n:0": (G + 50, "Castle Poster"),
    "10o:0": (G + 51, "Zenith Wing"),
    "12l:0": (G + 52, "Virus" + Z),
    "14n:0": (G + 53, "The Light"),
    "15h:0": (G + 54, "Tri"),
    "15h:1": (G + 55, "Hec"),
    "15h:2": (G + 56, "Ta"),
    "15h:3": (G + 57, "Trihecta"),
    "16w:0": (G + 58, "Cactony"),
    # batch 2
    "148:1": (G + 59, "Save Point"),
    "17n:1": (G + 60, "Lancer" + Z),
    "17n:2": (G + 61, "Splat"),
    "10p:0": (G + 62, "Signery"),
    "11y:0": (G + 63, "Weather Duo"),
    "12d:1": (G + 64, "Shadow Mantle"),
    "12d:2": (G + 65, "Pixel Friend" + Z),
    "12f:1": (G + 66, "The soul"),
    "16l:2": (G + 67, "Mantle Holder"),
    "16l:3": (G + 68, "Friendling"),
    # batch 3 (2026-12-14)
    # (77 and 78 were Ferroll and Yelloriel: their author deleted both posts, so they left the pool 2026-12-24)
    "17z:0": (G + 79, "Agile Water"),
    "185:0": (G + 80, "Aqua's Pattern"),
    "185:1": (G + 81, "Seth's Pattern"),
    "185:2": (G + 82, "Yellow's Pattern"),
    "18k:0": (G + 83, "Skateboard"),
    "18x:0": (G + 84, "Pain Scale"),
    # batch 4 (2026-12-25)
    "11m:0": (G + 85, "Armored Undyne" + Z),
    "11r:0": (G + 86, "Business Dude" + Z),
    "11s:0": (G + 87, "Spawn Overseer"),
    "11t:0": (G + 88, "John G. Takis"),
    "12m:0": (G + 89, "Arcade Queen"),
    "12n:0": (G + 90, "First Aid"),
    "12n:1": (G + 91, "First Aid" + Z),
    "12o:0": (G + 92, "Indominable Hope"),
    "12o:1": (G + 93, "Indominable Hope" + Z),
    "12p:0": (G + 94, "Twirl"),
    "12p:1": (G + 95, "Twirl" + Z),
    "12q:0": (G + 96, "Rushdown"),
    "12r:0": (G + 97, "Fair Play"),
    "12s:0": (G + 98, "Exploit"),
    "12s:1": (G + 99, "Exploit" + Z),
    "12s:2": (G + 100, "Purple Flower"),
    "12t:0": (G + 101, "Stop, Criminell!!"),
    "12t:1": (G + 102, "Stop, Criminell!!" + Z),
    "13a:0": (G + 103, "Fire Extinguisher"),
    "139:1": (G + 105, "Gerson Statue"),
    "13c:0": (G + 106, "Campfire" + Z),
    "13h:0": (G + 107, "Jitterbuggerer"),
    "144:0": (G + 108, "Pedla"),
    "143:0": (G + 109, "Clock Robot"),
    "141:0": (G + 110, "Mr. Screen"),
    "140:0": (G + 111, "Jandroid" + Z),
    "13y:0": (G + 112, "Shambling Miner" + Z),
    "13x:0": (G + 113, "Manta"),
    "13w:0": (G + 114, "Flier"),
    "13v:0": (G + 115, "Vendy"),
    "13v:1": (G + 116, "Gravity Granola"),
    "13u:0": (G + 117, "Boba Drinker"),
    "14a:0": (G + 118, "Cool Bone" + Z),
    "14e:0": (G + 119, "Mooch"),
    "14k:0": (G + 120, "Heartbreak"),
    "14k:1": (G + 121, "Date Night"),
    "14k:2": (G + 122, "Rejection"),
    "14k:3": (G + 123, "Cleave"),
    "14k:4": (G + 124, "Maze"),
    "14k:5": (G + 125, "Warped Perception"),
    "14k:6": (G + 126, "Transition"),
    "14k:7": (G + 127, "Mean Face"),
    "14k:8": (G + 128, "Elusive Exclusive"),
    "14k:9": (G + 129, "Tearjerker"),
    "14k:10": (G + 130, "Dance Battle"),
    "14k:11": (G + 131, "Royal Switch"),
    "14k:12": (G + 132, "Switch Doors"),
    "14g:0": (G + 133, "Takoyaki Stand"),
    "159:0": (G + 134, "SWORD"),
    "15g:0": (G + 136, "Bath Bombs"),
    "15f:0": (G + 137, "Card Treasure"),
    "15e:0": (G + 138, "Top Bakery Sweets"),
    "11l:1": (G + 139, "Cowboy Flowey"),
    "11f:0": (G + 140, "Virus" + Z + Z),
    "12a:0": (G + 141, "Burning Tree"),
    "12c:0": (G + 142, "Wall Plug Chain"),
    "12j:0": (G + 143, "Queenriel"),
    "13p:0": (G + 144, "Tao"),
    "13s:0": (G + 145, "Mr. Sunshine"),
    "14b:0": (G + 146, "Rosa" + Z),
    "14c:0": (G + 147, "Ed"),
    "14d:0": (G + 148, "Delta Rock"),
    "15d:0": (G + 149, "Bounty Board"),
    "16j:0": (G + 150, "Hex Flame"),
    "174:0": (G + 151, "Diner Menu"),
    "175:0": (G + 152, "Recycling Bin"),
    "17c:0": (G + 153, "Lanino & Elnina"),
    "176:0": (G + 154, "Pixel Monster" + Z),
    "16v:1": (G + 156, "AXIS MODEL 14"),
    "17f:0": (G + 157, "Pacify"),
    "17u:0": (G + 158, "Titan Eye"),
    "17t:0": (G + 159, "Mail Whale"),
    "186:0": (G + 160, "The Warrior" + Z),
    "187:0": (G + 161, "Spook"),
    "188:0": (G + 162, "Recruiter"),
    "18b:0": (G + 163, "Overcome"),
    "18c:0": (G + 164, "Hymn"),
    "18d:0": (G + 165, "Bitter Tear"),
    "18j:0": (G + 166, "Study"),
    "18j:1": (G + 167, "Insight"),
    "18l:0": (G + 168, "Honeydew Vendor"),
    "18l:1": (G + 169, "Honeydew Coffee"),
    "18l:2": (G + 170, "G.B Bear"),
    "18r:0": (G + 171, "The Final"),
    "18i:0": (G + 172, "Wizardry"),
    "18z:0": (G + 173, "Melting Undyne"),
    "194:0": (G + 174, "Aqua Kris" + Z),
    "194:1": (G + 175, "Yellow Kris"),
    "194:2": (G + 176, "Heal Prayer Kris"),
    "194:3": (G + 177, "Rude Buster Kris"),
    "196:0": (G + 178, "Wig Plug"),
    "196:1": (G + 179, "Wall Plug Chain" + Z),
    "197:0": (G + 180, "Mr. Sunshine" + Z),
    "19b:0": (G + 181, "Shooting Bud"),
    "19d:0": (G + 182, "Ranger Ralsei"),
    "19i:0": (G + 183, "Kris Manual"),
    "19j:0": (G + 184, "Casette"),
    "19k:0": (G + 185, "Jigsaw Joe"),
    "19k:1": (G + 186, "Jigsaw Piece"),
    "19t:0": (G + 187, "Mail Whale" + Z),
    "19t:1": (G + 188, "Mail"),
    "19u:0": (G + 189, "Squeme"),
    "19u:1": (G + 190, "Grand Meal"),
    "19u:2": (G + 191, "Harsh Rain"),
    "19u:3": (G + 192, "Overcome" + Z),
    "19u:4": (G + 193, "Gift For You!"),
    "19u:5": (G + 194, "Deal Denied"),
    "19u:6": (G + 195, "Selflessness"),
    "19v:0": (G + 196, "Reset Bell"),
    "19w:0": (G + 197, "Pixel Pippins"),
    "1a3:0": (G + 203, "Shell"),
    "1a3:1": (G + 204, "Falling Hammer"),
    "1a3:2": (G + 205, "Detonation Hammer"),
    "1a4:0": (G + 206, "Pixel Rouxls"),
    "1a4:1": (G + 207, "Pixel Box"),
    "1a7:0": (G + 208, "Scarfmark"),
    "1ad:0": (G + 209, "Quiz Vortex"),
    "1ak:0": (G + 212, "Ice Cap Trio"),
    "1al:0": (G + 213, "Wall Temmie"),
    "1am:0": (G + 214, "Long Leg Tem"),
    "1an:0": (G + 215, "Chef Susie"),
    "1av:0": (G + 216, "Frog Spaceship"),
    "1av:1": (G + 217, "Knight Frog"),
    "1av:2": (G + 218, "Meca Froggit"),
    "1az:0": (G + 219, "Candle Stand"),
    "1ay:0": (G + 220, "Asgore Flower"),
    "1aw:0": (G + 221, "Shooting Bud" + Z),
    "1ax:0": (G + 222, "Noelle Undertale"),
    "1b9:0": (G + 223, "Dancing Santa"),
    "1b6:0": (G + 224, "Lillypad"),
    "1bb:0": (G + 225, "Funny Egg"),
    "1bc:0": (G + 226, "Short Mike"),
    "1bc:1": (G + 227, "Dancing Kikky"),
    "1bd:0": (G + 228, "Waitress Lion"),
    "1be:0": (G + 229, "Band Sweet"),
    "1bf:0": (G + 230, "Band K_K"),
    "1bh:0": (G + 231, "Takoyaki Stand" + Z),
    # batch 5 (2026-12-30)
    "1bk:0": (G + 233, "Telephone"),
    "1bo:0": (G + 234, "Freak Heads"),
    "1bu:0": (G + 235, "Chainsaw"),
    "1bv:0": (G + 236, "Goosic"),
    "1by:0": (G + 237, "Server Kris"),
    "1bz:0": (G + 238, "Chef Susie" + Z),
    "1c0:0": (G + 239, "Chef Ralsei" + Z),
    "1c1:0": (G + 240, "Pixel Rouxls" + Z),
    "1c2:0": (G + 241, "Micro Froggit"),
    "1c3:0": (G + 242, "White Plants"),
    "1c4:0": (G + 243, "Flier" + Z),
    "1c7:0": (G + 244, "Scuffed Machine"),
    "1cb:0": (G + 245, "Telly-Vis"),
    "1cc:1": (G + 247, "AFTERLIFE Flowey"),
    "1cc:2": (G + 248, "Clay Specimen"),
    "1cc:3": (G + 249, "Paper Specimen"),
    "1cc:4": (G + 250, "Patchwork Specimen"),
    "1cc:5": (G + 251, "Mechanic Specimen"),
    "1cc:6": (G + 252, "Organic Specimen"),
    "1cc:7": (G + 253, "Polygonal Specimen"),
    "1cd:0": (G + 254, "Zen Looker"),
    "1ce:0": (G + 255, "Dancing Santa" + Z),
    "1cf:0": (G + 256, "Sound of Justice" + Z),
    "1cg:0": (G + 257, "Poppup"),
    "1ch:0": (G + 258, "Plugged Berdly"),
    "1ci:0": (G + 259, "Waterfall Flower"),
    # batch 6 (2026-12-31): strezah's five, picture-only until then
    "1bq:0": (G + 260, "Golf Flag"),
    "1br:0": (G + 261, "White Mage"),
    "1bs:0": (G + 262, "Samurai Guard"),
    "1bt:0": (G + 263, "Sporting Guard"),
    "1bw:0": (G + 264, "Madjick Head"),
}
# Artifacts (quests too): same number range as the cards, never reused.
ARTIFACTS = {
    "177:0": (G + 69, "Rainbow Petal"),
    "148:0": (G + 70, "Refuse to Die"),
    "17n:0": (G + 71, "The Bad Guy"),
    "12d:0": (G + 72, "Sword Route"),
    "12f:0": (G + 73, "THE ANGEL'S HEAVEN"),
    "12k:0": (G + 74, "The SOUL"),
    "16l:0": (G + 75, "Become a HERO"),
    "16l:1": (G + 76, "The Shadow Mantle"),
    # batch 4
    "139:0": (G + 104, "Echo"),
    "16v:0": (G + 155, "DEFENS1VE PR0TOCOL"),
    "19y:0": (G + 198, "Old Man's Study"),
    "19y:1": (G + 199, "Crab Apple"),
    "19y:2": (G + 200, "Cloudy Glasses"),
    "19y:3": (G + 201, "Sea Tea"),
    "19y:4": (G + 202, "Worn Notebook"),
    # batch 5
    "1cc:0": (G + 246, "AFTERLIFE"),
}
CHASING_SPEARS = G + 232    # the game's own Chasing Spears artifact, which the engine doesn't have
# The Switch soul (14k): its passive is the post's "Switch Soul Passive"; pool.json lists it for the Decks page.
# souls: key (WZS + 32 hex digits, 7100000000… is ours), name, its two colours
SWITCH_SOUL = "WZS71000000000040008000000000000001"
SOULS = {"14k:13": ("WZS71000000000040008000000000000001", "Switch", ["#41fcff", "#ff0000"])}
# Built because a ticked card needs them, though they aren't ticked themselves (they can go in a deck).
ALSO = ["13u:0"]

# Card -> the quest it starts (the boss's deck swap adds these itself; game_start does it otherwise).
QUESTS = {"148:1": "148:0", "17n:1": "17n:0", "12d:1": "12d:0", "12f:1": "12f:0", "16l:2": "16l:0"}
# Enchantments that came with a tagged card's post (built so the card works).
ENCHANTMENTS = {"10e:1": "gallery-fluffy-tail", "10k:0": "gallery-honey", "10p:1": "gallery-enchantery",
                "11y:1": "gallery-sun", "11y:2": "gallery-rain",
                "13u:1": "gallery-coolant", "19y:5": "gallery-retirement-funds"}
NOTES = {
    "1bw:0": "Each neighbor swaps its own ATK and HP. Delay buffs the same monsters, wherever they stand on your board by then.",
    "1bs:0": "Only Royal Guards with a Dust effect. The erased card's own Dust, not one it got from others.",
    "1br:0": "You count as an ally. Cards that heal: _HEALS in cards.py (no TOKEN cards, not itself).",
    "1bq:0": "The slot has an enchantment when its Magic triggers.",
    "1bo:0": "Buffs = its ATK and HP buffs.",
    "1bu:0": "\"You Erased\" = by one of your own cards or effects.",
    "1bv:0": "The +1/+1 and Haste are there only while it is on the board and you hold exactly 7 cards (a full hand).",
    "1by:0": "A random empty enemy slot without an enchantment.",
    "1bz:0": "Rounded down: a 5 G card is 2 slots. Uses the card's current cost.",
    "1c0:0": "It counts HP above the card's base HP. \"It\" = the Food Stack this card made.",
    "1c1:0": "Counts the cards in your hand before you play this, itself included.",
    "1c3:0": "Molds of both players count.",
    "1c4:0": "Positive effects = keywords like Taunt, Candy or Dodge, not stat buffs.",
    "1c7:0": "It's a new copy, without buffs.",
    "1cb:0": "The random card can be a DETERMINATION card, never a TOKEN. The new card counts as Generated by this too, so its Support can turn it again.",
    "1cc:0": "The first keywords: Clay Haste, Paper Dodge (1), Patchwork Candy, Mechanic Armor, Organic Taunt, Polygonal Darkspawn. A Specimen you turned into gets them first, then its own Magic triggers.",
    "1cc:1": "A Specimen you turned into counts as summoned. With none left it stays a 9/9 and still gets the keywords.",
    "1cc:2": "The copy is made by Clay Specimen, so _AFTERLIFE_ gives it nothing. It stops when its base HP would be 0.",
    "1cc:3": "It takes only ATK the monster has.",
    "1cf:0": "In the order you first played them.",
    "1cg:0": "It goes back and forth until one side has no room left.",
    "10f:0": "\"a non-DT monster\" = a random non-DT, non-token monster from the whole card list.",
    "10e:1": "The monster on its slot turns into a copy of each non-Charge, non-DT monster played (by either player), keeping its own current ATK/HP.",
    "120:0": "Dream and Arcane Codes are cast by the card, like any card that casts a spell (choices random).",
    "136:0": "+1/+3/+2 read as cost/ATK/HP (UC's 3-number order). \"Its adjacent monsters\" = the cards next to it in hand.",
    "134:0": "Healing beyond full HP becomes +HP (max HP) on this.",
    "130:0": "Each non-DT monster in hand becomes a Golden Mirror holding it (released by Golden Mirror's own effect).",
    "12z:0": "Left side: the new Color Switch is summoned to the leftmost empty slot and its Magic runs again (by its own position).",
    "13b:0": "Erases 5 random cards from your dustpile; needs at least 5.",
    "13b:1": "Erases 5 random cards from your dustpile; needs at least 5.",
    "169:0": "Unique = different cards (by name).",
    "16n:0": "Checked after it attacks or takes DMG (that's when Transparency goes).",
    "16x:1": "\"Deal 2 DMG\" (left side) hits a random enemy monster, or the enemy if there's none.",
    "171:0": "\"The target\" = the target of the spell you cast.",
    "17r:0": "Uses the G you have at your turn end. Left: Haste, right: Taunt (Switch is by position).",
    "15h:0": "\"Have\" = on your board or in your hand; one of each is Erased.",
    "15h:1": "\"Have\" = on your board or in your hand; one of each is Erased.",
    "15h:2": "\"Have\" = on your board or in your hand; one of each is Erased.",
    "14n:0": "\"The copy\" = the Loop copy the chosen monster makes; at your next turn end it's replaced with an exact copy at -2 cost (min 1).",
    "12l:0": "Fatigue DMG = your next fatigue amount (it counts up like drawing from an empty deck).",
    "16p:0": "\"2 cards in your hand\" = 2 random monsters in your hand.",
    "148:1": "Its Delay is set when it's played and runs at that turn's end.",
    "148:0": "A DT monster dying at the goal gives no reward; the quest waits at the goal for a non-DT one.",
    "17n:2": "Excess = DMG past the adjacent monsters' HP, added up.",
    "10p:1": "Turns active = its owner's turn ends. Moving it makes a new one (count starts again).",
    "11y:0": "Left side = your 2 left slots, right side = your 2 right slots (existing enchantments replaced).",
    "12d:0": "One-time reward (the text doesn't say it resets).",
    "12f:0": "\"Every monster wherever they are\" = your monsters on the board, in hand and in the deck.",
    "12k:0": "The upgraded SOUL is the artifact Frisk gives for that soul (Worn Dagger, Tough Glove, Empty Gun, Burnt Pan, Toy Knife, Ballet Shoes, Torn Notebook). While The SOUL is active, your SOUL itself does nothing. A cost of 0 is even.",
    "16l:1": "Counters are lost after the draw; with an empty deck nothing is buffed.",
    "16l:3": "Draws the top non-Friendling card of your deck.",
    "17z:0": "Hands all its Dodge to a random other ally (it loses it); with no other ally it keeps it.",
    "185:0": "The cheapest such spell (random if tied); the copy picks a random target if it needs one.",
    "185:1": "Program (1): if you have 1 G, spend it to do the effect once more.",
    "185:2": "Only when the killer is a monster. Not Silenced when Quick Draw kills it exactly (its Bullseye).",
    "18k:0": "Switch by position, like the other Switch cards (left: +1 HP, right: +1 ATK).",
    "18x:0": "Each hit on its own. The 3-DMG bonus applies even if the hit kills it.",
    "11m:0": "Playing a second one sets the counters again. Its Spears attack the lowest HP enemy (you count as one).",
    "11r:0": "With 0 G it does nothing on the right.",
    "11s:0": "The Taunt and Darkspawn are there only while it is on the board and not Silenced.",
    "11t:0": "7 real draws: cards past a full hand are Erased, and an empty deck deals Fatigue DMG.",
    "12n:0": "\"Give Dodge (1)\" = at least 1 Dodge; \"+1 Dodge\" on other cards adds.",
    "12q:0": "Nothing in front of the chosen monster: nothing happens.",
    "12r:0": "No room for the Blue Rose: your cards don't get cheaper.",
    "139:0": "On its owner's turn start and turn end. A tie deals the 5 DMG to both players.",
    "13c:0": "_The Flames_ = the game's The Flame, on any slot you choose. HP is healed 1 at a time, to random damaged ally monsters.",
    "13v:0": "Both monsters have to die in the same fight.",
    "13u:0": "Not ticked: built because Coolant needs it.",
    "13u:1": "Killed in combat doesn't count. The +2 ATK goes to an enemy of the slot's owner.",
    "14k:0": "Halving rounds up (7 HP becomes 4). Switch on a spell goes by the target's slot.",
    "14k:4": "The -2 cost is for the copy you get.",
    "14k:5": "The copy is made after halving. Taunt or Dodge by where the monster stands at the end of the turn.",
    "14k:6": "With no monster that fits in your hand, Program (1) still gives the ally monster Haste.",
    "14k:13": "Your turns 2, 4, 6…: the first monster you summon that turn.",
    "14g:0": "-2 cost at the end of the turn, on the card you chose.",
    "15e:0": "It has to be alive at the end of the turn.",
    "11l:1": "_Cycle_ counts this monster's own Bullseyes: odd = left, even = right.",
    "13p:0": "Any non-TOKEN monster of the game (not gallery cards) that has a Magic. Target and choices are random.",
    "14c:0": "Both sides' monsters, including your own.",
    "16v:0": "Your opponent isn't affected. Counters: 2 when it's activated and at each of your turn starts.",
    "17u:0": "It doesn't answer an attack while it is attacking itself (two of them would never stop).",
    "18b:0": "Written as \"takes 2 less DMG\", so regular Armor doesn't change. Two of them: 4 less. Silence removes it.",
    "18i:0": "The cast spell picks random targets.",
    "18r:0": "All rarities count, TOKEN and DETERMINATION too.",
    "18z:0": "The other monster keeps at least 1 HP.",
    "194:2": "Candy's healing counts. You count as an ally.",
    "194:1": "The Shock is lost before the 3 DMG, so a kill with exactly 3 gives it right back.",
    "196:0": "The copy is drawn from your deck, if there is one.",
    "19u:1": "With no excess healing nothing is summoned.",
    "19u:2": "Neighbours are worked out before anything dies. An empty slot stops the rain.",
    "19u:4": "If the enemy hand is full, the copy is Erased.",
    "19y:5": "Slots 1 to 4: Crab Apple, Cloudy Glasses, Sea Tea, Worn Notebook. It stays until the Program is paid.",
    "1a3:0": "The new Shell grows from the base stats of the one that got the Bullseye.",
    "1ad:0": "Only cards still in your hand get the -1 cost.",
    "1av:0": "Frogs = the Froggit tribe, plus this post's own Frog cards.",
    "1av:1": "Positive effects = keywords like Taunt, Candy or Dodge, not stat buffs.",
    "1ax:0": "It grows every time it goes back: +2/+1 and +1 base cost each trip.",
    "1b9:0": "It has to be alive at the end of the turn.",
    "1bb:0": "With several, the leftmost one takes the DMG.",
    "1bc:1": "You can win the Support back once.",
    "1bf:0": "Healing past full HP is lost. The base HP is only gained when it was at full HP.",
}

# ---------------------------------------------------------------- text: gallery wording -> UC markup
try:
    _UC_IDS = {c['name'].lower(): c['id'] for c in _json.load(open('/dc/AllCards.json'))}
except Exception:  # noqa: BLE001 (tests without the card list)
    _UC_IDS = {}
_OUR_IDS = {}
for _cid, _n in IDS.values():
    _OUR_IDS.setdefault(_n.replace(Z, '').lower(), _cid)        # first card with a name wins
_OUR_ARTIFACTS = {name.lower(): aid for aid, name in ARTIFACTS.values()}
_KW = ["Turn start", "Turn end", "Magic", "Dust", "Taunt", "Haste", "Charge", "Armor", "Dodge", "Turbo",
       "Support", "Shock", "Bullseye", "Delay", "Loop", "Darkspawn", "Candy", "Transparency", "Paralyze",
       "Silenced", "Silence", "Erase", "Generated", "Need", "Wanted", "Program", "Switch", "Catch", "Release",
       "Fatigue", "Disarmed", "Invulnerable", "Synergy", "Mold Spore"]
_KW_RE = _re.compile(r"\b(" + "|".join(_re.escape(k) for k in sorted(_KW, key=len, reverse=True)) + r")\b")


_SOUL_RE = _re.compile(r"\b(DETERMINATION|BRAVERY|JUSTICE|KINDNESS|PATIENCE|INTEGRITY|PERSEVERANCE)\b(?=[^a-z]*(?:\b[A-Z]{6,}\b|\s|$))")
_OUR_ARTIFACTS["defens1ve pr0toc0l"] = _OUR_ARTIFACTS["defens1ve pr0tocol"]
_OUR_ARTIFACTS.update({"chasing spears": 81, "preservation": 11})


def _card_ref(m, post=None):
    name = m.group(1).strip().rstrip('.')
    plural = False
    # a card from the same gallery post first (its own token), then ours, then UC's
    local = {n.replace(Z, '').lower(): cid for k, (cid, n) in IDS.items() if post and k.split(':')[0] == post}
    look = lambda n: local.get(n) or _OUR_IDS.get(n) or _UC_IDS.get(n)
    cid = look(name.lower())
    if cid is None and name.lower().endswith('s'):
        cid = look(name[:-1].lower())
        plural = cid is not None
    if cid is None and name.lower() == "dainty scard":
        cid = _OUR_IDS.get("dainty scarf")
    if cid is None and name.lower().startswith("thrashing machine"):
        cid, plural = _UC_IDS.get("thrashing m"), name.lower().endswith('s')
    return "{{CARD:%d|%d}}" % (cid, 2 if plural else 1) if cid else name


def _emphasis(m):
    aid = _OUR_ARTIFACTS.get(m.group(1).strip().lower())
    return "\0{{ARTIFACT:%d}}\0" % aid if aid else m.group(1)


def uc(text, post=None):
    """The author's text in UC markup: keywords, card references, stats, DMG/ATK/HP/G."""
    t = text.replace("\n", " ").replace("[[", "\1").replace("]]", "\2")     # [[left]] or [[right]]
    t = _re.sub(r"\{([^{}]+)\}", lambda m: "\0" + _card_ref(m, post) + "\0", t)    # {Card}
    t = _re.sub(r"_([^_\0]+)_", _emphasis, t)                               # author emphasis / artifacts
    parts = t.split("\0")
    for i in range(0, len(parts), 2):                                      # not inside {{CARD:…}}
        s = parts[i]
        s = _re.sub(r"([+-]\d+)/([+-]\d+)/([+-]\d+)", r"{{STATS:\1|\2|\3}}", s)
        s = _re.sub(r"(?<![\w/])(\d+)/(\d+)/(\d+)(?![\w/])", r"{{STATS:\1|\2|\3}}", s)
        s = _re.sub(r"(?<![\w/])(\d+)/(\d+)(?![\w/])", r"{{STATS:\1|\2}}", s)
        s = _re.sub(r"([+-]\d+)/([+-]\d+)", r"{{STATS:\1|\2}}", s)
        s = _re.sub(r"\bTurn (Start|End)\b", lambda m: "Turn " + m.group(1).lower(), s)
        s = _SOUL_RE.sub(lambda m: "{{SOUL:%s}}" % m.group(1), s)
        s = _KW_RE.sub(lambda m: "{{KW:%s}}" % m.group(1).upper().replace(" ", "_"), s)
        s = _re.sub(r"\bKR\b", "{{KR}}", s)
        s = _re.sub(r"\bDMG\b", "{{DMG}}", s)
        s = _re.sub(r"(?<![A-Za-z])ATK\b", "{{ATK}}", s)
        s = _re.sub(r"(?<![A-Za-z])HP\b", "{{HP}}", s)
        s = _re.sub(r"(\d+)\+? ?G\b", lambda m: m.group(0).replace("G", "{{GOLD}}"), s)
        s = _re.sub(r"(?<=[a-z] )G\b", "{{GOLD}}", s)
        s = _re.sub(r"\bcost\b", "{{COST}}", s)
        s = s.replace("{{KW:SILENCED}}", "{{KW:SILENCE}}d")
        parts[i] = s
    sides = iter(("LEFT", "RIGHT") * 9)
    t = _re.sub("\1([^\1\2]*)\2", lambda m: "{{SWITCH_%s:1|%s}}" % (next(sides), m.group(1)), "".join(parts))
    return t.strip()


def _rar(r):
    exp_name, _, rar_name = str(r or "BASE_COMMON").partition("_")
    exp = {"BASE": Expansion.BASE, "DELTARUNE": Expansion.DELTARUNE, "UTY": Expansion.UTY}.get(exp_name, Expansion.BASE)
    rar = {"BASE": CardRarity.BASE, "COMMON": CardRarity.COMMON, "RARE": CardRarity.RARE, "EPIC": CardRarity.EPIC,
           "LEGENDARY": CardRarity.LEGENDARY, "DETERMINATION": CardRarity.DETERMINATION,
           "TOKEN": CardRarity.TOKEN}.get(rar_name, CardRarity.COMMON)
    return rar, exp


def gcard(key, *, cost, text, rarity, attack=None, hp=None, keywords=None, statuses=None, tribes=None, soul_id=None):
    """@card for a gallery card: id/name from IDS, art from the gallery, text in UC markup."""
    cid, name = IDS[key]
    post, n = key.split(":")
    rar, exp = _rar(rarity)
    kw = dict(name=name, description=uc(text, post), rarity=rar, expansion=exp, cost=cost,
              image=CustomImage(f"art/{post}-{n}.png"))
    if attack is not None:
        kw.update(attack=attack, hp=hp)
    if keywords is not None:
        kw['keywords'] = keywords
    if statuses:
        kw['statuses'] = statuses
    if tribes:
        kw['tribes'] = tribes
    if soul_id:
        kw['soul_id'] = soul_id
    return card(cid, **kw)


def _id(key):
    return IDS[key][0]


def _name(key):
    return IDS[key][1]


# ---- shared engine pieces (batch 4; the same block is item 27 of Wizascript's wz_ir_ext.py: whichever loads first installs it)
import deltacards.engine.timing_windows as _tw27
import deltacards.actions.results as _res27
from deltacards.actions.base import ActionContext as _Ctx27, evaluate_expr as _eval27, Action as _Action27, ActionCall as _Call27, ActionOutcome as _Outcome27, Arg as _Arg27
from deltacards.actions.standard import SpendGold as _Spend27, Hit as _Hit27, AdvanceTurn as _Advance27, TriggerAbility as _Trigger27
from deltacards.engine.game import Game as _Game27
from deltacards.engine.modifiers import RulesEngine as _Rules27, IntModifier as _Mod27, ModKind as _Kind27, DamageLayer as _DLayer27
from deltacards.model.cards import Card as _Card27, Monster as _Monster27
from deltacards.model.enums import Ability as _Ab27, CardKeyword as _Kw27, CardStatusId as _St27, CardZone as _Zone27


def _install27():
    from dataclasses import dataclass
    from typing import ClassVar
    from deltacards.model.entity import Entity

    # "a turn ends" (either player's; after their Turn end effects) and "a Program effect is triggered", as events
    @dataclass(slots=True, kw_only=True)
    class TurnEndedResult(_res27.ActionResult):
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        player_id: object

    @dataclass(slots=True, kw_only=True)
    class ProgramTriggeredResult(_res27.ActionResult):
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        player_id: object
        amount: int

    # Candy heals its monster directly at the end of its owner's turn (no healing event): told here, for "whenever this is healed"
    @dataclass(slots=True, kw_only=True)
    class CandyHealedResult(_res27.ActionResult):
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        player_id: object
        monster_id: int
        amount: int

    class AnnounceCandy(_Action27):
        healed: _Arg27[object] = _Arg27(raw=True)

        def execute(self, healed, *, ctx, **kwargs):
            return _Outcome27(success=True, presentation_results=(), results=[
                CandyHealedResult(source_id=m.id, player_id=m.controller_id, monster_id=m.id, amount=n) for m, n in healed])

    class AnnounceTurnEnd(_Action27):
        player: _Arg27['Player'] = _Arg27()

        def execute(self, player, *, ctx, **kwargs):
            return _Outcome27(success=True, results=[TurnEndedResult(source_id=player.id, player_id=player.id)], presentation_results=())

    orig_end = _tw27.run_player_end_turn_window

    def end_window(ctx, player):
        candy = [(m, m.hp_missing) for m in player.board.cards if m.keywords & _Kw27.CANDY]
        gen, sent, first = orig_end(ctx, player), None, True
        while True:
            try:
                item = gen.send(sent)
            except StopIteration:
                return
            if first:
                first = False
                healed = [(m, before - m.hp_missing) for m, before in candy if before > m.hp_missing]
                if healed:
                    yield AnnounceCandy(healed=healed)
            if isinstance(item, _Advance27):
                yield AnnounceTurnEnd(player=player)
            sent = yield item

    _tw27.run_player_end_turn_window = end_window
    import deltacards.actions.standard as std
    if hasattr(std, 'run_player_end_turn_window'):
        std.run_player_end_turn_window = end_window

    # Rules a card's class can carry (blocks: implementation "wzRules"):
    #   wz_pays_program = 5             ally Program effects costing up to that deal DMG to this instead of spending G
    #   wz_lends = (predicate, keywords)  ally monsters the predicate fits have these keywords while this is on the board
    #   wz_locks_cards = condition      while it's true, this card's player can't play cards
    #   wz_from_hand = True             its event reactions also work from its owner's hand
    for name, value in (('wz_pays_program', 0), ('wz_lends', None), ('wz_locks_cards', None), ('wz_from_hand', False)):
        setattr(Entity, name, value)
    orig_spend = _Spend27.execute

    def spend(self, player, amount, allow_partial, reason, card, is_generated, *, ctx, **kwargs):
        if reason != 'program':
            return orig_spend(self, player, amount, allow_partial, reason, card, is_generated, ctx=ctx, **kwargs)
        paid = next((m for m in player.board.cards if 0 < amount <= m.wz_pays_program and not m.silenced), None)
        note = lambda: ProgramTriggeredResult(source_id=ctx.source.id, player_id=player.id, amount=amount)
        if paid is not None:
            return _Outcome27(success=True, results=[note()], presentation_results=(), affected=[player],
                              action_calls=[_Call27(_Hit27(target=paid, damage=amount), source=ctx.source)])
        out = orig_spend(self, player, amount, allow_partial, reason, card, is_generated, ctx=ctx, **kwargs)
        if out.success:
            shown = list(out.results)
            out.results = [*shown, note()]
            out.presentation_results = shown
        return out

    _Spend27.execute = spend

    # "takes N less DMG": a status, so Silence and leaving the board end it and exact copies keep it. It shows as a number on the card.
    tough = object.__new__(_St27)
    tough._name_, tough._value_, tough.__objclass__, tough._sort_order_ = 'WZ_TOUGH', 'wz_tough', _St27, 99   # (shown as the Armor icon with its number)
    try:
        import wz_text   # Boss Mode's own texts: what hovering the icon says
        wz_text.ENTRIES['status-wz-tough'] = "This monster takes that much less {{DMG}} from all sources. (Positive status effect)"
    except ImportError:
        pass

    class ToughMods:
        def __init__(self, card, n):
            self.id, self.card, self.n = card.id, card, n

        def iter_modifiers(self, game):
            card, n = self.card, self.n
            yield _Mod27(kind=_Kind27.DAMAGE, layer=_DLayer27.ADD, source=card, description=f'Takes {n} less DMG',
                         applies=lambda q: q.target is card, apply=lambda dmg, q: dmg - n)

    orig_sources = _Rules27.iter_modifier_sources

    def sources(self):
        yield from orig_sources(self)
        for player in self.game.players.values():
            for card in player.board.cards:
                n = card.statuses.get(tough, 0)
                if n:
                    yield ToughMods(card, n)

    _Rules27.iter_modifier_sources = sources

    class TakeLess(_Action27):
        target: _Arg27['Monster'] = _Arg27(many=True)
        amount: _Arg27[int] = _Arg27()

        def execute(self, target, amount, *, ctx, **kwargs):
            if not isinstance(target, _Monster27) or target.zone is not _Zone27.BOARD or amount <= 0:
                return _Outcome27(success=False)
            target.set_status(tough, target.statuses.get(tough, 0) + amount)
            return _Outcome27(success=True, affected=[target])

    # keywords a card lends its allies
    def aura_of(card):
        out = _Kw27.NONE
        if isinstance(card, _Monster27) and card.zone is _Zone27.BOARD and card.game is not None:
            for o in card.game.players[card.controller_id].board.cards:
                lends = o.wz_lends
                if lends is not None and not o.__dict__.get('_wz_kw', _Kw27.NONE) & _Kw27.SILENCED \
                        and lends[0].test(entity=card, ctx=_Ctx27(game=card.game, source=o)):
                    out |= lends[1]
        return out

    def get_kw(self):
        own = self.__dict__.get('_wz_kw', _Kw27.NONE)
        return own | aura_of(self)

    def set_kw(self, value):
        own = self.__dict__.get('_wz_kw', _Kw27.NONE)
        lent = aura_of(self) & ~own if hasattr(self, '_zone') and hasattr(self, 'game') else _Kw27.NONE
        self.__dict__['_wz_kw'] = value & ~lent

    _Card27.keywords = property(get_kw, set_kw)
    orig_add = _Card27.add_keyword

    def add_keyword(self, keyword):
        self.__dict__['_wz_kw'] = self.__dict__.get('_wz_kw', _Kw27.NONE) | keyword   # really its own, aura or not
        self._invalidate_rules()

    _Card27.add_keyword = add_keyword

    orig_exact = _Card27.copy_exact_state_from

    def copy_exact(self, other):
        orig_exact(self, other)
        self.__dict__['_wz_kw'] = other.__dict__.get('_wz_kw', _Kw27.NONE) & ~_Kw27.HASTE   # not what an aura lent it
        self._invalidate_rules()

    _Card27.copy_exact_state_from = copy_exact

    orig_can = _Game27.can_play_from_hand

    def can_play(self, player, card_id, pos=None):
        for e in (*player.artifacts, *player.board.cards):
            if e.wz_locks_cards is not None and getattr(e, 'active', True) and not getattr(e, 'silenced', False) \
                    and bool(_eval27(e.wz_locks_cards, ctx=_Ctx27(game=self, source=e))):
                return False, 'cannot_play'
        return orig_can(self, player, card_id, pos)

    _Game27.can_play_from_hand = can_play

    orig_events = _Game27._iter_event_sources_of_player

    def event_sources(self, player, board_only=False):
        yield from orig_events(self, player, board_only)
        if not board_only:
            for c in list(player.hand.cards):
                if c.wz_from_hand:
                    yield c

    _Game27._iter_event_sources_of_player = event_sources

    # a random monster's Magic, as if `source` had it: random target, random choices
    class RandomMagic(_Action27):
        def execute(self, *, ctx, **kwargs):
            game, me = ctx.game, ctx.source
            if not isinstance(me, _Card27):
                return _Outcome27(success=False)
            player = game.player(me.controller_id)
            pool = []
            for t in game.content.cards.templates:
                if t.id >= 1_000_000 or t.type.name != 'MONSTER' or t.rarity.name == 'TOKEN':
                    continue
                pool.append(t)
            rng = game.rng
            for _ in range(200):
                t = rng.choice(pool)
                donor = game.create_card(t.id, controller_id=player.id, creator_id=me.id, creator_base_identity=me.base_identity)
                effect = donor.get_ability(_Ab27.MAGIC)
                if effect is None:
                    continue
                target = None
                if donor.targets is not None:
                    options = [o for o in game.play_target_options(card=donor, player=player) if o is not me]
                    if not options:
                        continue
                    target = rng.choice(options)
                return _Outcome27(success=True, affected=[me], action_calls=[
                    _Call27(effect, source=me, env={'target': target, 'loop_copy': None, '_auto_choose': True, 'wz_magic_of': t.name})])
            return _Outcome27(success=False)

    # a spell of several souls: its soul reads as the first one and equals each of them (like wz_ir_ext 26)
    class MultiSoul(str):
        def __new__(cls, first, souls=()):
            self = str.__new__(cls, first)
            self.souls = frozenset(str.__str__(s) for s in souls) | {str.__str__(self)}
            return self

        def __getnewargs__(self):
            return str.__str__(self), tuple(self.souls)

        def __eq__(self, other):
            if hasattr(other, 'souls'):
                return bool(self.souls & other.souls)
            return isinstance(other, str) and other in self.souls

        def __ne__(self, other):
            return not self == other

        __hash__ = str.__hash__

    class Wz27:
        pass
    api = Wz27()
    api.MultiSoul, api.CandyHealed = MultiSoul, CandyHealedResult
    api.TurnEnded, api.ProgramTriggered, api.TOUGH, api.TakeLess, api.RandomMagic = \
        TurnEndedResult, ProgramTriggeredResult, tough, TakeLess, RandomMagic
    _res27._wz27 = api


if not hasattr(_res27, '_wz27'):
    _install27()
WZ27 = _res27._wz27


# ---- more shared engine pieces (batch 5; item 28 of wz_ir_ext.py has the same block)
def _install28():
    from dataclasses import dataclass
    from typing import ClassVar
    from deltacards.actions.standard import Erase as _Erase28
    from deltacards.model.snapshots import CardSnapshot as _Snap28

    # "you Erased a card from your hand": by one of your own cards or effects
    @dataclass(slots=True, kw_only=True)
    class HandErasedResult(_res27.ActionResult):
        history_subject_attr: ClassVar[str | None] = 'card'
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        history_card_id_attr: ClassVar[str | None] = 'card_id'
        player_id: object
        card_id: int
        card: _Snap28

    orig_erase = _Erase28.execute

    def erase(self, target, *, ctx, **kwargs):
        mine = isinstance(target, _Card27) and target.zone is _Zone27.HAND \
            and getattr(ctx.source, 'controller_id', None) == target.controller_id
        snap = target.to_snapshot() if mine else None
        out = orig_erase(self, target, ctx=ctx, **kwargs)
        if mine and out.success:
            shown = list(out.results)
            out.results = [*shown, HandErasedResult(source_id=ctx.source.id, player_id=target.controller_id, card_id=target.id, card=snap)]
            out.presentation_results = shown
        return out

    _Erase28.execute = erase

    # new monsters straight to the dustpile (nothing is summoned or killed)
    class ToDustpile(_Action27):
        target: _Arg27['Monster'] = _Arg27(many=True)
        controller: _Arg27['Player'] = _Arg27()

        def execute(self, target, controller, *, ctx, **kwargs):
            if not isinstance(target, _Monster27) or target.zone is not _Zone27.INVALID or target.death_finalization_locks > 0:
                return _Outcome27(success=False)
            ctx.game.move_card(target, controller.id, _Zone27.DUSTPILE)
            return _Outcome27(success=True, affected=[target])

    # the good keywords and statuses (stat buffs stay)
    good = (_Kw27.TAUNT | _Kw27.CHARGE | _Kw27.HASTE | _Kw27.ARMOR | _Kw27.CANDY | _Kw27.TRANSPARENCY | _Kw27.INVULNERABLE
            | _Kw27.DARKSPAWN | _Kw27.FLOWERY_POWER)

    class RemovePositive(_Action27):
        target: _Arg27['Card'] = _Arg27(many=True)

        def execute(self, target, *, ctx, **kwargs):
            if not isinstance(target, _Card27) or target.zone not in (_Zone27.BOARD, _Zone27.HAND, _Zone27.DECK, _Zone27.INVALID):
                return _Outcome27(success=False)
            target.keywords &= ~good
            for status in (_St27.DODGE, _St27.LOOP, _res27._wz27.TOUGH):
                target.statuses.pop(status, None)
            target._invalidate_rules()
            return _Outcome27(success=True, affected=[target])

    # two more rules a card's class can carry (blocks: wzRules overheal, noTurnDraw):
    #   wz_overheal = True       healing past its full HP becomes +HP (Bubble Lad)
    #   wz_no_turn_draw = True   its player doesn't draw a card at the start of their turn (Giant Hand)
    from deltacards.model.entity import Entity
    from deltacards.actions.standard import DrawNext as _Next28
    Entity.wz_overheal = False
    Entity.wz_no_turn_draw = False
    # on the monster's own heal(), which every heal ends in: the Heal action and Candy's, which has no action
    orig_heal = _Monster27.heal

    def heal(self, amount):
        over = self.wz_overheal and self.zone is _Zone27.BOARD and not self.silenced
        missing = self.hp_missing if over else 0
        out = orig_heal(self, amount)
        if over and int(amount) > missing:
            self.buff(0, 0, int(amount) - missing, None, None, None)
        return out

    _Monster27.heal = heal
    # the turn-start draw is in the start window: left out there
    orig_start = _tw27.run_player_start_turn_window

    def start_window(ctx, player):
        gen, sent = orig_start(ctx, player), None
        while True:
            try:
                item = gen.send(sent)
            except StopIteration:
                return
            if isinstance(item, _Next28) and getattr(item, 'reason', None) == 'turn_start' and any(
                    e.wz_no_turn_draw and not getattr(e, 'silenced', False) and getattr(e, 'active', True)
                    for e in (*player.board.cards, *player.artifacts)):
                sent = None
                continue
            sent = yield item

    _tw27.run_player_start_turn_window = start_window
    import deltacards.actions.standard as std
    if hasattr(std, 'run_player_start_turn_window'):
        std.run_player_start_turn_window = start_window

    class Wz28:
        pass
    api = Wz28()
    api.HandErased, api.ToDustpile, api.RemovePositive = HandErasedResult, ToDustpile, RemovePositive
    _res27._wz28 = api


if not hasattr(_res27, '_wz28'):
    _install28()
WZ28 = _res27._wz28


def HAND_ERASED(player=YOU, *, scope=THIS_GAME):
    """Cards that player Erased from their own hand."""
    from deltacards.dsl.history import HistorySelector
    return HistorySelector(result_type=WZ28.HandErased, player=player, scope=scope)


# ================================================================== the cards

@gcard("10f:0", cost=3, attack=2, hp=3, rarity="DELTARUNE_COMMON",
       text="Magic: Turn into a copy of a non-DT monster with this monster's stats.")
class GardenFox(Monster):
    keep_atk: Var[int] = Var(int)
    keep_hp: Var[int] = Var(int)
    new: Var[Card] = Var(Card)
    magic = (
        SetVar(var=keep_atk, value=SELF.attack)
        >> SetVar(var=keep_hp, value=SELF.hp)
        >> SetVar(var=new, value=(CARD_LIBRARY & IS_MONSTER & NON_DT & NON_TOKEN & (TEMPLATE_ID != SELF.template_id)) >> RANDOM(1) >> GENERATE_CARD())
        >> SELF.turn_into(new)
        >> new.set_stats(attack=keep_atk, hp=keep_hp)
    )


@enchantment('gallery-fluffy-tail', name="Fluffy $$$$ing Tail",
             description=uc("After a non-Charge non-DT monster is played, turn the monster on this slot into a copy of it with this monster's current stats. Turn end: If this slot is empty, this effect expires."),
             image=CustomImage("art/10e-1.png"))
class FluffyTail(Enchantment):
    old: Var[Card] = Var(Card)
    new: Var[Card] = Var(Card)
    atk: Var[int] = Var(int, default=0)
    life: Var[int] = Var(int, default=0)

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if not res.is_played or res.monster.slot_id == self.slot_id:
            return None
        played = game.entity(res.monster_id)
        slot = game.entity(self.slot_id)
        mine = game.entity(slot.monster_id) if getattr(slot, 'monster_id', None) is not None else None
        if mine is None or played is None or mine is played:
            return None
        if CardKeyword.CHARGE in getattr(played, 'keywords', ()) or played.template.rarity is CardRarity.DETERMINATION:
            return None
        return (   # (its stats are read when this runs: something else may have hit it first)
            SetVar(var=FluffyTail.old, value=THIS_SLOT_MONSTER)
            >> SetVar(var=FluffyTail.atk, value=FluffyTail.old.attack)
            >> SetVar(var=FluffyTail.life, value=FluffyTail.old.hp)
            >> SetVar(var=FluffyTail.new, value=RESOLVE_ENTITY(played.id) >> AS_TEMPLATES() >> GENERATE_CARD())
            >> FluffyTail.old.turn_into(FluffyTail.new)
            >> FluffyTail.new.set_stats(attack=FluffyTail.atk, hp=FluffyTail.life)
        )

    turn_end = Check(COUNT(THIS_SLOT_MONSTER) == 0).to(SELF.expire_enchantment())


@gcard("10e:0", cost=8, attack=6, hp=8, rarity="DELTARUNE_EPIC",
       text="Magic: Enchant this slot with _Fluffy $$$$ing Tail_.")
class Netskie(Monster):
    magic = SLOT_OF(SELF).enchant(ENCHANTMENT_BY_NAME("Fluffy $$$$ing Tail"))


@gcard("10j:0", cost=3, attack=3, hp=2, rarity="DELTARUNE_RARE",
       text="Magic: Look at the top 3 cards of your deck and choose one. Erase it to draw 2 cards.")
class FortuneCatti(Monster):
    magic = YOU.choose(DECK.top(3)).to(
        CHOICE_SELECTED.erase() >> (YOU.draw_next() * 2)
    )


@enchantment('gallery-honey', name="Honey",
             description=uc("After the monster on this slot attacks, if it is damaged, heal 2 HP to it and this effect expires."))
class Honey(Enchantment):
    @on_event(AttackResolvedResult)
    def on_attack_resolved(self, res, game, **kwargs):
        if res.attacker.slot_id != self.slot_id:
            return None
        attacker = game.entity(res.attacker_id)
        if not isinstance(attacker, Monster) or attacker.zone is not CardZone.BOARD or attacker.hp_missing <= 0:
            return None
        return attacker.actions.heal(2) >> SELF.expire_enchantment()


@gcard("10k:1", cost=3, attack=3, hp=3, rarity="UTY_COMMON",
       text="Magic: Enchant all ally slots with _Honey_.")
class HoneyCooler(Monster):
    magic = ALLY_SLOTS.enchant(ENCHANTMENT_BY_NAME("Honey"))


@gcard("10k:2", cost=4, attack=3, hp=5, rarity="UTY_RARE",
       text="Support: Enchant the attacker's slot with _Honey_.")
class Honeybear(Monster):
    support = SLOT_OF(ATTACKER).enchant(ENCHANTMENT_BY_NAME("Honey"))


@gcard("11o:0", cost=4, attack=4, hp=4, rarity="DELTARUNE_RARE", statuses={LOOP: 1},
       text="Loop (1). Magic: Deal 1 DMG to all enemies.")
class AquasDanmaku(Monster):
    magic = ENEMIES.hit(1)


@gcard("11o:1", cost=4, attack=5, hp=4, rarity="DELTARUNE_EPIC",
       text="Turn start: Add a {Knife} to your hand.")
class AquaKris(Monster):
    turn_start = GENERATE_CARD("Knife").to_hand()


@gcard("11z:1", cost=1, rarity="DELTARUNE_TOKEN", text="Give a monster in your hand +3 HP.")
class DaintyScarf(Spell):
    magic = YOU.choose(HAND & IS_MONSTER).to(CHOICE_SELECTED.buff(hp=+3))


@gcard("11z:2", cost=1, rarity="DELTARUNE_TOKEN", text="Give a monster in your hand +2 ATK.")
class BraveAxe(Spell):
    magic = YOU.choose(HAND & IS_MONSTER).to(CHOICE_SELECTED.buff(attack=+2))


@gcard("11z:0", cost=8, attack=6, hp=9, rarity="DELTARUNE_LEGENDARY",
       text="Magic: Add a {Jar of Worms} to your hand. Turn end: Switch: Add a [[{Dainty Scarf}]] or [[{Brave Axe}]] to your hand.")
class ShopRouxls(Monster):
    magic = GENERATE_CARD("Jar of Worms").to_hand()
    turn_end = Switch(
        left=GENERATE_CARD(_name("11z:1")).to_hand(),
        right=GENERATE_CARD(_name("11z:2")).to_hand(),
    )


@gcard("120:0", cost=3, attack=3, hp=3, rarity="UTY_EPIC", tribes=[Tribe.DOG],
       text="Magic: Choose a card in your hand. Cast {Dream} on it, then cast {Arcane Codes}.")
class CoderDog(Monster):
    magic = YOU.choose(HAND).to(
        Cast(card=GENERATE_CARD("Dream"), controller=YOU, effect_target=CHOICE_SELECTED)
        >> Cast(card=GENERATE_CARD("Arcane Codes"), controller=YOU)
    )


@gcard("126:0", cost=3, attack=2, hp=2, rarity="DELTARUNE_EPIC", keywords=KR,
       text="KR. After a monster dies, summon a _Silenced_ {Virus}.")
class Virus(Monster):
    spawn: Var[Card] = Var(Card)

    @on_event(MonsterKilledResult)
    def on_monster_killed(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.monster_id == self.id:
            return None
        return (
            SetVar(var=Virus.spawn, value=CARD_BY_NAME(_name("126:0")) >> GENERATE_CARD())
            >> Virus.spawn.summon()
            >> Virus.spawn.silence()
        )


@gcard("127:0", cost=8, attack=5, hp=6, rarity="DELTARUNE_EPIC",
       text="Magic: Switch: [[Summon two {Thrashing Machines} with 2/2]] or [[one with 4/4 and Taunt]].")
class HandsomeLancer(Monster):
    _one: Var[Card] = Var(Card)
    magic = Switch(
        left=(GENERATE_CARD("Thrashing Machine").summon(attack=2, hp=2) * 2),
        right=(
            SetVar(var=_one, value=GENERATE_CARD("Thrashing Machine"))
            >> _one.summon(attack=4, hp=4)
            >> _one.add_keyword(TAUNT)
        ),
    )


@gcard("136:0", cost=4, attack=2, hp=4, rarity="DELTARUNE_LEGENDARY",
       text="Magic: Give a monster in your hand +2 cost. Delay: Give its adjacent monsters +1/+3/+2.")
class OldMan(Monster):
    chosen: StateVar[int] = StateVar(default=0)
    magic = YOU.choose(HAND & IS_MONSTER).to(
        CHOICE_SELECTED.buff(cost=+2)
        >> SetEntityState(state_var=chosen, value=CHOICE_SELECTED.id)
        >> SELF.schedule_delay_effect()
    )
    delay = Check(chosen != 0).to(Check(RESOLVE_ENTITY(chosen) & HAND).to(
        (ADJACENT_IN_HAND(RESOLVE_ENTITY(chosen)) & IS_MONSTER).buff(cost=+1, attack=+3, hp=+2)
    ))


@gcard("135:0", cost=4, attack=5, hp=5, rarity="UTY_COMMON",
       text="Magic: Steal 2 G from the opponent. Delay: Your opponent earns 4 G.")
class Kangarufus(Monster):
    stolen: Var[int] = Var(int)
    magic = (
        SetVar(var=stolen, value=LEAST(2, OPPONENT.gold))
        >> OPPONENT.spend_gold(stolen, allow_partial=True)
        >> YOU.earn_gold(stolen)
        >> SELF.schedule_delay_effect()
    )
    delay = OPPONENT.earn_gold(4)


@gcard("134:0", cost=4, attack=4, hp=1, rarity="UTY_RARE", keywords=CANDY,
       text="Candy. Excess healing to this is converted to HP buffs.")
class BubbleLad(Monster):
    wz_overheal = True


@gcard("131:0", cost=6, attack=3, hp=4, rarity="UTY_COMMON", statuses={DODGE: 4},
       text="Dodge (4). Whenever you draw a card, lose 1 Dodge.")
class MrCursor(Monster):
    @on_event(CardDrawnResult)
    def on_card_drawn(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id:
            return None
        return SELF.set_status(DODGE, value=GREATEST(0, SELF.status(DODGE) - 1))


@gcard("130:0", cost=12, attack=4, hp=4, rarity="UTY_EPIC",
       text="Magic: Turn all non-DT monsters in your hand into {Golden Mirrors} that Catch them.")
class Kanako(Monster):
    mirror: Var[Card] = Var(Card)
    each: Var[Card] = Var(Card)
    magic = ForEach(
        HAND & IS_MONSTER & NON_DT,
        var=each,
        effect=(
            SetVar(var=mirror, value=GENERATE_CARD("Golden Mirror"))
            >> mirror.to_hand()
            >> mirror.catch(each)
        ),
    )


@gcard("12z:0", cost=5, attack=4, hp=3, rarity="BASE_RARE",
       text="Magic: Switch: [[Summon a {Color Switch} and trigger its Magic]] or [[give -2/-1 to all ally monsters]].")
class ColorSwitch(Monster):
    _new: Var[Card] = Var(Card)
    magic = Switch(
        left=(
            SetVar(var=_new, value=CARD_BY_NAME(_name("12z:0")) >> GENERATE_CARD())
            >> _new.summon()
            >> _new.trigger_ability(Ability.MAGIC)
        ),
        right=ALLY_MONSTERS.buff(attack=-2, hp=-1),
    )


@gcard("12x:0", cost=6, attack=4, hp=7, rarity="UTY_EPIC",
       text="Whenever you summon a monster adjacent to this, kill it and gain +1 base ATK. Dust: Draw a card for each base ATK buff this had.")
class Furnace(Monster):
    eaten: StateVar[int] = StateVar(default=0)

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id or res.monster_id == self.id:
            return None
        m = game.entity(res.monster_id)
        if m is None or m.zone is not CardZone.BOARD or abs(m.pos - self.pos) != 1:
            return None
        return (
            m.actions.kill()
            >> SELF.set_base_stats(attack=SELF.base.attack + 1)
            >> SetEntityState(state_var=Furnace.eaten, value=Furnace.eaten + 1)
        )

    dust = For(eaten, YOU.draw_next())


@gcard("12w:0", cost=6, attack=3, hp=7, rarity="DELTARUNE_EPIC", keywords=DARKSPAWN,
       text="Darkspawn. Whenever an enemy monster is summoned, attack it.")
class SoundOfJustice(Monster):
    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id == self.controller_id:
            return None
        return SELF.force_attack(RESOLVE_ENTITY(res.monster_id))


@gcard("132:0", cost=8, attack=0, hp=8, rarity="UTY_RARE", keywords=HASTE,
       text="Haste. This has ATK equal to the current turn count. Bullseye: Gain Taunt and +2 HP.")
class SteamworksClock(Monster):
    def iter_modifiers(self, game):
        yield IntModifier(
            kind=ModKind.ATTACK, layer=StatLayer.ADD, source=self,
            description="ATK equal to the current turn count",
            applies=lambda q: q.monster is self,
            apply=lambda attack, q: attack + game.turn,
        )

    bullseye = SELF.add_keyword(TAUNT) >> SELF.buff(hp=+2)


def _erase_five_then(effect):
    return Check(COUNT(DUSTPILE) >= 5).to((DUSTPILE >> RANDOM(5)).erase() >> effect)


@gcard("13b:1", cost=6, attack=5, hp=4, rarity="BASE_TOKEN", keywords=HASTE,
       text="Haste. Dust: Erase 5 cards from your dustpile to enchant this slot with _The Flame_.")
class BurningHouse(Monster):
    dust = _erase_five_then(DEATH_SLOT.enchant(ENCHANTMENT_BY_NAME("The Flame")))


@gcard("13b:0", cost=7, attack=6, hp=6, rarity="BASE_EPIC", keywords=TAUNT,
       text="Taunt. Dust: Erase 5 cards from your dustpile to summon {Burning House}.")
class UndynesHouse(Monster):
    dust = _erase_five_then((CARD_BY_NAME(_name("13b:1")) >> GENERATE_CARD()).summon(pos=DEATH_SLOT.pos))


@gcard("15a:0", cost=7, attack=4, hp=6, rarity="BASE_EPIC",
       text="After you summon a monster costing 1 or less G, turn it into {Too Many Dogs}.")
class DogStatue(Monster):
    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id or res.monster_id == self.id:
            return None
        m = game.entity(res.monster_id)
        if m is None or m.cost > 1:
            return None
        return m.actions.turn_into(CARD_BY_NAME("Too Many Dogs") >> GENERATE_CARD())


@gcard("169:0", cost=2, attack=2, hp=3, rarity="DELTARUNE_EPIC",
       text="Need: 2+ unique ally 0-cost monsters. Magic: Add a copy of each ally 0-cost monster to your hand with +1/+1.")
class FarmerShi(Monster):
    need = COUNT_DISTINCT(ALLY_MONSTERS & (COST == 0), TEMPLATE_ID) >= 2
    _copy: Var[Card] = Var(Card)
    each: Var[Card] = Var(Card)
    magic = ForEach(
        ALLY_MONSTERS & (COST == 0) & ~SELF,
        var=each,
        effect=(
            SetVar(var=_copy, value=each >> COPY())
            >> _copy.to_hand()
            >> _copy.buff(attack=+1, hp=+1)
        ),
    )


@gcard("16g:0", cost=5, attack=1, hp=7, rarity="UTY_EPIC", keywords=ARMOR | HASTE,
       text="Armor. Haste. After this takes DMG, gain ATK equal to DMG taken.")
class BrokenAxis(Monster):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or res.killed or self.zone is not CardZone.BOARD or res.amount <= 0:
            return None
        return SELF.buff(attack=res.amount)


@gcard("16n:0", cost=4, attack=2, hp=4, rarity="DELTARUNE_RARE", keywords=TRANSPARENCY,
       text="Transparency. After this loses Transparency, draw a card. Give it -2 cost if this doesn't have full HP.")
class TreeGraffiti(Monster):
    was_hidden: StateVar[bool] = StateVar(default=True)
    drawn: Var[Card] = Var(Card)

    @on_event(AttackResolvedResult)
    def on_attack(self, res, game, **kwargs):
        return self._lost(game) if res.attacker_id == self.id else None

    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        return self._lost(game) if res.target_id == self.id and not res.killed else None

    def _lost(self, game):
        if self.zone is not CardZone.BOARD or self.has_keyword(TRANSPARENCY):
            return None
        return Check(TreeGraffiti.was_hidden & EXISTS(DECK)).to(
            SetEntityState(state_var=TreeGraffiti.was_hidden, value=False)
            >> SetVar(var=TreeGraffiti.drawn, value=DECK.first())
            >> YOU.draw(TreeGraffiti.drawn)
            >> Check(SELF.hp < SELF.max_hp).to(TreeGraffiti.drawn.buff(cost=-2))
        )


@gcard("16p:0", cost=5, attack=3, hp=6, rarity="DELTARUNE_EPIC", keywords=TAUNT,
       text="Taunt. You don't draw a card at the start of your turn. Turn start: Give this and 2 cards in your hand +2 HP.")
class GiantHand(Monster):
    wz_no_turn_draw = True
    turn_start = SELF.buff(hp=+2) >> ((HAND & IS_MONSTER) >> RANDOM(2)).buff(hp=+2)


@gcard("17g:1", cost=2, attack=2, hp=1, rarity="DELTARUNE_TOKEN",
       text="Whenever {Singer Pink} releases a monster, double it's ATK and HP.")
class CheeringDummy(Monster):
    pass  # Singer Pink's Dust does the doubling, once per Cheering Dummy on the board


@gcard("17g:0", cost=8, attack=4, hp=5, rarity="DELTARUNE_LEGENDARY",
       text="Magic: Catch a non-DT monster in your hand. Fill your board with {Cheering Dummies}. Dust: Release it to your hand with it's ATK and HP halved.")
class SingerPink(Monster):
    released: Var[Card] = Var(Card)
    magic = (
        Check(EXISTS(HAND & IS_MONSTER & NON_DT)).to(
            YOU.choose(HAND & IS_MONSTER & NON_DT).to(SELF.catch(CHOICE_SELECTED))
        )
        >> FillBoard(YOU, CARD_BY_NAME(_name("17g:1")))
    )
    dust = SELF.release_caught_card(var=released).to(
        released.to_hand()
        >> released.halve_stats(round_up=False, halve_cost=False)
        >> For(COUNT(BOARD & (TEMPLATE_NAME == _name("17g:1")) & ~HAS_KEYWORD(SILENCED)),
               released.set_stats(attack=released.attack * 2, hp=released.hp * 2))
    )


@gcard("16x:1", cost=2, attack=2, hp=2, rarity="UTY_TOKEN",
       text="Magic: Switch: [[Deal 2 DMG]] or [[Gain +2 HP and draw a card]].")
class Sawblade(Monster):
    magic = Switch(
        left=Check(EXISTS(ENEMY_MONSTERS)).to((ENEMY_MONSTERS >> RANDOM(1)).hit(2), else_=OPPONENT.hit(2)),
        right=SELF.buff(hp=+2) >> YOU.draw_next(),
    )


@gcard("16x:0", cost=5, attack=6, hp=4, rarity="UTY_EPIC", tribes=[Tribe.ROYAL_GUARD],
       text="Magic: Turn a card and any to its left in your hand into {Sawblades}.")
class Red(Monster):
    each: Var[Card] = Var(Card)
    magic = YOU.choose(HAND).to(
        ForEach(
            CHOICE_SELECTED | LEFT_OF_HAND(CHOICE_SELECTED),
            var=each,
            effect=each.turn_into(CARD_BY_NAME(_name("16x:1")) >> GENERATE_CARD()),
        )
    )


@gcard("16z:0", cost=4, attack=4, hp=5, rarity="UTY_COMMON",
       text="Magic: Summon a 1/1 {Cracked Geode} for the opponent.")
class ShamblingMiner(Monster):
    magic = GENERATE_CARD("Cracked Geode", controller=OPPONENT).summon(controller=OPPONENT, attack=1, hp=1)


@gcard("170:0", cost=4, attack=4, hp=3, rarity="DELTARUNE_COMMON", tribes=[Tribe.PLANT],
       text="Magic: Draw 2 cards and give them -1 cost. Dust: Erase the rightmost card in your hand.")
class TwirlFlower(Monster):
    _drawn: Var[Card] = Var(Card)
    magic = For(2, SetVar(var=_drawn, value=DECK.first()) >> YOU.draw(_drawn) >> _drawn.buff(cost=-1))
    dust = HAND.last().erase()   # the rightmost card in hand (RIGHTMOST only works on the board)


@gcard("171:0", cost=4, attack=4, hp=3, rarity="DELTARUNE_RARE",
       text="Shock: Give the target +2 HP. If there's no target alive, gain +2 HP instead. Magic: Add a {Pie} to your hand.")
class ChefRalsei(Monster):
    shock = NO_EFFECT   # (its icon; the effect is on_spell, which knows the spell's target)
    magic = GENERATE_CARD("Pie").to_hand()

    @on_event(SpellCastResult)
    def on_spell(self, res, game, **kwargs):
        # Shock: only spells you play, with a base cost of 2 or more
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id or not res.is_played or res.card.base.cost < 2:
            return None
        t = game.entity(res.target.id) if getattr(res, 'target', None) is not None and hasattr(res.target, 'id') else None
        if isinstance(t, Monster) and t.zone is CardZone.BOARD and t.hp > 0:
            return t.actions.buff(hp=+2)
        return SELF.buff(hp=+2)


@gcard("17r:0", cost=7, attack=5, hp=8, rarity="DELTARUNE_LEGENDARY", keywords=HASTE,
       text="Haste. Delay: Switch: If this is alive, spend G equal to this cards current HP add a 0-cost copy of the most expensive non-DT monster from the enemy hand to your hand and give it [[Haste]] or [[Taunt]].")
class ProphecyPanel(Monster):
    _copy: Var[Card] = Var(Card)
    magic = SELF.schedule_delay_effect()
    delay = Check((SELF & BOARD) & EXISTS(OPPONENT_HAND & IS_MONSTER & NON_DT)).to(
        SpendGold(player=YOU, amount=SELF.hp, reason='effect').to(
            SetVar(var=_copy, value=(OPPONENT_HAND & IS_MONSTER & NON_DT) >> MAX(COST) >> COPY())
            >> _copy.to_hand(controller=YOU)
            >> _copy.set_stats(cost=0)
            >> Switch(left=_copy.add_keyword(HASTE), right=_copy.add_keyword(TAUNT))
        )
    )


@gcard("10m:0", cost=3, attack=2, hp=5, rarity="DELTARUNE_EPIC",
       text="Magic: Paralyze an enemy monster. Dust: Silence it.")
class JailHandcuff(Monster):
    targets = ENEMY_MONSTERS
    jailed: StateVar[int] = StateVar(default=0)
    magic = SetEntityState(state_var=jailed, value=TARGET.id) >> TARGET.paralyze()
    # Nothing jailed (no enemy monster when it was played): nothing to Silence.
    dust = Check(jailed != 0).to(Check(RESOLVE_ENTITY(jailed) & ALL_MONSTERS).to(RESOLVE_ENTITY(jailed).silence()))


@gcard("10n:0", cost=3, attack=4, hp=3, rarity="UTY_RARE",
       text="Need: 3+ damaged monsters in the board. Magic: Add 2 {Drafts} to your hand.")
class CastlePoster(Monster):
    need = COUNT(ALL_MONSTERS & DAMAGED) >= 3
    magic = GENERATE_CARD("Draft").to_hand() * 2


def _excess_on_death(cls_key):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or not res.killed or res.excess_damage <= 0 or getattr(self, 'silenced', False):
            return None
        return ENEMY_MONSTERS.hit(res.excess_damage)
    return on_damaged


@gcard("10o:0", cost=7, attack=3, hp=4, rarity="UTY_EPIC", keywords=HASTE,
       text="Haste. Dust: Deal DMG to all enemy monsters equal to the excess DMG this received.")
class ZenithWing(Monster):
    on_damaged = _excess_on_death("10o:0")


@gcard("16w:0", cost=3, attack=2, hp=5, rarity="UTY_COMMON",
       text="Dust: Deal DMG to all enemy monsters equal to excess DMG this took.")
class Cactony(Monster):
    on_damaged = _excess_on_death("16w:0")


def _FatigueSoFar():
    """The controller's fatigue count (what their last fatigue hit dealt). Made inside a function so
    the content loader, which looks at every class in this file, doesn't take it for a card."""
    class FatigueSoFar(ValueExpr):
        def eval(self, ctx, entity=None, **kwargs):
            return ctx.game.player(ctx.source.controller_id).fatigue_counter
    return FatigueSoFar()


@gcard("12l:0", cost=2, attack=1, hp=3, rarity="DELTARUNE_RARE",
       text="Turbo: Take Fatigue damage. This gains ATK and HP equal to the damage dealt.\nDust: Add 2 {Virus} to your deck.")
class Virus2(Monster):
    turbo = (
        TakeFatigueDamage(player=YOU)
        >> SELF.buff(attack=_FatigueSoFar(), hp=_FatigueSoFar())
    )
    dust = (CARD_BY_NAME(_name("12l:0")) >> GENERATE_CARD()).to_deck() * 2


@gcard("14n:0", cost=7, attack=5, hp=6, rarity="DELTARUNE_LEGENDARY", keywords=TRANSPARENCY,
       text="Transparency. Magic: Choose a monster in your hand (Max. EPIC) and give it +1 Loop. Delay: Replace the copy with an exact one and give it -2 cost (Min. 1 cost).")
class TheLight(Monster):
    looped: StateVar[int] = StateVar(default=0)
    magic = Check(EXISTS(HAND & IS_MONSTER & (RARITY <= CardRarity.EPIC))).to(
        YOU.choose(HAND & IS_MONSTER & (RARITY <= CardRarity.EPIC)).to(
            CHOICE_SELECTED.set_status(LOOP, value=CHOICE_SELECTED.status(LOOP) + 1)
            >> SetEntityState(state_var=looped, value=CHOICE_SELECTED.template_id)
            >> SELF.schedule_delay_effect()
        )
    )
    # The Loop copy is made when the chosen monster is played; at this card's Delay, any Loop copy of it
    # in your hand is replaced with an exact copy at -2 cost (min 1).
    each: Var[Card] = Var(Card)
    new: Var[Card] = Var(Card)
    delay = ForEach(
        HAND & GENERATED & (TEMPLATE_ID == looped),
        var=each,
        effect=(
            SetVar(var=new, value=each >> EXACT_COPY())
            >> each.turn_into(new)
            >> new.buff(cost=-2, min_cost=1)
        ),
    )


def _trio(me, a, b):
    have = lambda n: EXISTS((BOARD | HAND) & (TEMPLATE_NAME == n) & ~SELF)
    pick = lambda n: ((BOARD | HAND) & (TEMPLATE_NAME == n) & ~SELF).first()
    return Check(have(a) & have(b)).to(
        pick(a).erase() >> pick(b).erase() >> SELF.turn_into(CARD_BY_NAME(_name("15h:3")) >> GENERATE_CARD())
    )


@gcard("15h:3", cost=7, attack=7, hp=5, rarity="UTY_TOKEN", keywords=HASTE | ARMOR | TAUNT,
       text="Haste. Armor. Taunt. Dust: Summon {Tri}, {Hec}, and {Ta}.")
class Trihecta(Monster):
    dust = (
        (CARD_BY_NAME(_name("15h:0")) >> GENERATE_CARD()).summon()
        >> (CARD_BY_NAME(_name("15h:1")) >> GENERATE_CARD()).summon()
        >> (CARD_BY_NAME(_name("15h:2")) >> GENERATE_CARD()).summon()
    )


@gcard("15h:0", cost=2, attack=2, hp=1, rarity="UTY_RARE", keywords=ARMOR,
       text="Armor. Magic: If you have {Hec} and {Ta}, turn into {Trihecta} and Erase them.")
class Tri(Monster):
    magic = _trio("Tri", "Hec", "Ta")


@gcard("15h:1", cost=2, attack=2, hp=2, rarity="UTY_RARE", keywords=HASTE,
       text="Haste. Magic: If you have {Tri} and {Ta}, turn into {Trihecta} and Erase them.")
class Hec(Monster):
    magic = _trio("Hec", "Tri", "Ta")


@gcard("15h:2", cost=2, attack=2, hp=2, rarity="UTY_RARE", keywords=TAUNT,
       text="Taunt. Magic: If you have {Tri} and {Hec}, turn into {Trihecta} and Erase them.")
class Ta(Monster):
    magic = _trio("Ta", "Tri", "Hec")


# ================================================================== batch 2: quests, artifacts, enchantments

def _art(key):
    post, n = key.split(":")
    return CustomImage(f"art/{post}-{n}.png")


def gartifact(key, *, text, rarity, goal=None, counter=0):
    """@artifact for a gallery artifact (a quest when goal is set): id/name from ARTIFACTS."""
    aid, name = ARTIFACTS[key]
    kw = dict(name=name, description=uc(text, key.split(':')[0]), rarity=getattr(ArtifactRarity, rarity), image=_art(key),
              initial_counter=counter)
    if goal is not None:
        kw.update(quest_goal=goal, overlay=_art(key))
    return artifact(aid, **kw)


def _script(fn):
    """An effect worked out in Python when it runs (not when the card is loaded): fn(ctx) returns an
    effect, None, or a generator that yields effects one at a time (each runs before the next is made).
    Made inside a function so the content loader doesn't take the class for content."""
    import types as _types
    from deltacards.engine.effects import EffectBase, EffectResult, effectify

    class Script(EffectBase):
        def __call__(self, *, ctx, **kwargs):
            out = fn(ctx)
            if isinstance(out, _types.GeneratorType):
                sent = None
                while True:
                    try:
                        eff = out.send(sent)
                    except StopIteration:
                        break
                    sent = (yield from effectify(eff)(ctx=ctx, **kwargs)) if eff is not None else None
            elif out is not None:
                return (yield from effectify(out)(ctx=ctx, **kwargs))
            return EffectResult(success=True)

    return Script()


def _me(ctx):
    return ctx.game.player(ctx.source.controller_id)


def _foe(ctx):
    return next(p for p in ctx.game.players.values() if p.id != ctx.source.controller_id)


def _quest_of(game, pid, key):
    aid = ARTIFACTS[key][0]
    for a in game.player(pid).artifacts:
        if getattr(a, 'definition_id', None) == aid and a.active:
            return a
    return None


def _gain_now(ctx, key, n, info=None):
    """+n counters on your quest `key` (capped at its goal); at the goal, a reset (or the quest
    ends), then its reward. Worked out now, so run it from inside a _script."""
    q = _quest_of(ctx.game, ctx.source.controller_id, key)
    if q is None or n <= 0:
        return None
    goal = q.quest_goal
    new = min(q.counter + n, goal)
    me = RESOLVE_ENTITY(q.id)
    eff = me.update_artifact_counter(new - q.counter) if new != q.counter else None
    if new >= goal:
        got = _REWARDS[key](ctx, q, info)
        if got is not None:
            reward, reset = got
            # The quest resets (or ends) before its reward: the reward can set off this same quest again, like a
            # copy from Refuse to Die that Furnace kills at once, and it would pay out forever while still at its goal.
            after = me.toggle_artifact(False) if reset is None else me.update_artifact_counter(reset - goal)
            eff = (eff >> after >> reward) if eff is not None else (after >> reward)
    return eff


def _gain(key, n, info=None):
    return _script(lambda ctx: _gain_now(ctx, key, n(ctx) if callable(n) else n, info))


def _new_card(ctx, template_id, snap=None):
    """A new card for you (an exact copy of a snapshot's state when given, at full HP)."""
    from dataclasses import replace as _replace
    c = ctx.game.create_card(template_id, controller_id=ctx.source.controller_id)
    if snap is not None:
        c.base = _replace(snap.base)
        c.keywords = snap.keywords & ~CardKeyword.HASTE
        c.statuses = dict(snap.statuses)
        c.active_abilities = set(snap.active_abilities)
        c.buffs = _replace(snap.buffs)
    return c


def _slots(ctx, player):
    return [ctx.game.board_slot(player, pos) for pos in range(player.board.MAX_CARDS)]


def _ench_name(ctx, slot):
    e = ctx.game.enchantment_on_slot(slot)
    return e.name if e is not None else None


def _excess_since(ctx, mark, *, source_id, target_ids=None):
    total = 0
    for r in ctx.game.log[mark:]:
        if isinstance(r, EntityDamagedResult) and r.source_id == source_id and (target_ids is None or r.target_id in target_ids):
            total += max(0, r.excess_damage or 0)
    return total


def _hit_then_excess(first, rest):
    """Hit `first` targets; the excess DMG they took goes as DMG to `rest` (both: fn(ctx) -> entities)."""
    def run(ctx):
        a = [e for e in first(ctx) if e is not None]
        b = [e for e in rest(ctx) if e is not None]
        mark = len(ctx.game.log)
        for e, dmg in a:
            yield RESOLVE_ENTITY(e.id).hit(dmg)
        excess = _excess_since(ctx, mark, source_id=ctx.source.id, target_ids={e.id for e, _ in a})
        if excess > 0:
            for e in b:
                if e.zone is CardZone.BOARD:
                    yield RESOLVE_ENTITY(e.id).hit(excess)
    return _script(run)


def _played_here(ench, res, game):
    """A monster was played on this enchantment's slot, other than the one whose Magic put it there
    (Magic resolves before the play's summon is recorded)."""
    if not res.is_played or res.monster.slot_id != ench.slot_id:
        return False
    return res.monster_id != getattr(ench, 'creator_id', None)


def _target(ctx):
    return TARGET.eval_optional_one(ctx=ctx)


def _adjacent(ctx):
    return ADJACENT(TARGET).eval(ctx=ctx)


# ---------------------------------------------------------------- 177 Rainbow Petal

@gartifact("177:0", rarity="COMMON", text="At the start of your fifth turn, add {Our Omega} to your hand.")
class RainbowPetal(Artifact):
    turn_start = Check(YOU.turn == 5).to(GENERATE_CARD("Our OMEGA").to_hand())


# ---------------------------------------------------------------- batch 3 (2026-12-14)

@gcard("17z:0", cost=5, attack=3, hp=3, rarity="BASE_EPIC", keywords=HASTE, statuses={DODGE: 2},
       text="Haste. Dodge (2). Turn start: Give this cards Dodge to a random ally monster.")
class AgileWater(Monster):
    _to: Var[Card] = Var(Card)
    turn_start = Check(SELF.status(DODGE) > 0).to(Check(EXISTS(ALLY_MONSTERS & ~SELF)).to(
        SetVar(var=_to, value=(ALLY_MONSTERS & ~SELF) >> RANDOM(1))
        >> _to.set_status(DODGE, value=_to.status(DODGE) + SELF.status(DODGE))
        >> SELF.set_status(DODGE, value=0)
    ))


@gcard("185:0", cost=4, attack=4, hp=4, rarity="DELTARUNE_RARE", keywords=WANTED,
       text="Wanted. Magic: Cast a copy of the cheapest non-TOKEN spell in your hand (Max. 6-cost).")
class AquasPattern(Monster):
    spell: Var[Card] = Var(Card)
    magic = SetVar(var=spell, value=(HAND & IS_SPELL & NON_TOKEN & (COST <= 6)) >> RANDOM(MAX_HAND_SIZE) >> MIN(COST)) >> Check(EXISTS(spell)).to(
        Cast(card=spell >> COPY(), controller=YOU)
    )


@gcard("185:1", cost=5, attack=3, hp=6, rarity="DELTARUNE_RARE", keywords=WANTED,
       text="Wanted. Shock: Give a random enemy monster KR and -1 ATK. If it already has KR, deal 2 DMG to it instead. Program (1): Repeat.")
class SethsPattern(Monster):
    program = NO_EFFECT   # (the Program icon)
    foe: Var[Card] = Var(Card)
    _once = SetVar(var=foe, value=ENEMY_MONSTERS >> RANDOM(1)) >> Check(EXISTS(foe)).to(
        Check(EXISTS(foe & HAS_KEYWORD(KR))).to(foe.hit(2), else_=foe.add_keyword(KR) >> foe.buff(attack=-1))
    )
    shock = _once >> Program(1).to(_once)


@gcard("185:2", cost=4, attack=3, hp=3, rarity="DELTARUNE_EPIC", keywords=WANTED | TRANSPARENCY,
       text="Wanted. Transparency. After an ally monster is killed, cast {Quick Draw} on its killer and Silence this. If the spell killed with no excess DMG, do not.")
class YellowsPattern(Monster):
    @on_event(MonsterKilledResult)
    def on_monster_killed(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or getattr(self, 'silenced', False) or res.monster_id == self.id:
            return None
        if res.monster.controller_id != self.controller_id:
            return None
        killer = game.entity(res.killer_id) if isinstance(res.killer_id, int) else None
        if killer is None or not isinstance(killer, Monster) or killer.zone is not CardZone.BOARD:
            return None
        kid = killer.id

        def run(ctx):
            mark = len(ctx.game.log)
            yield Cast(card=GENERATE_CARD("Quick Draw"), controller=YOU, effect_target=RESOLVE_ENTITY(kid))
            exact = any(isinstance(r, EntityDamagedResult) and r.target_id == kid and r.killed and (r.excess_damage or 0) == 0
                        for r in ctx.game.log[mark:])
            if not exact and ctx.source.zone is CardZone.BOARD:
                yield SELF.silence()
        return _script(run)


@gcard("18k:0", cost=3, attack=2, hp=5, rarity="DELTARUNE_COMMON",
       text="Turn start: Switch: [[Gain +1HP]] or [[Gain +1ATK]].\nTurn end: Move this into a random adjacent slot if possible.")
class Skateboard(Monster):
    turn_start = Switch(left=SELF.buff(hp=+1), right=SELF.buff(attack=+1))
    free: Var[TargetSelector] = Var(TargetSelector)
    turn_end = Check(EXISTS(SELF & BOARD)).to(
        SetVar(var=free, value=(ALLY_SLOTS & EMPTY_SLOT & ((AttrValue('pos') == SELF.pos - 1) | (AttrValue('pos') == SELF.pos + 1))) >> RANDOM(1))
        >> Check(EXISTS(free)).to(SELF.move_to(CardZone.BOARD, pos=free.pos))
    )


@gcard("18x:0", cost=6, attack=3, hp=6, rarity="DELTARUNE_EPIC",
       text="After this takes exactly: 1 DMG, gain +1 ATK and Haste. 2 DMG, gain +1 HP and Taunt. 3 DMG, give all other allies +2 HP.")
class PainScale(Monster):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or getattr(self, 'silenced', False):
            return None
        if res.amount == 1 and not res.killed:
            return SELF.buff(attack=+1) >> SELF.add_keyword(HASTE)
        if res.amount == 2 and not res.killed:
            return SELF.buff(hp=+1) >> SELF.add_keyword(TAUNT)
        if res.amount == 3:
            return (ALLY_MONSTERS & ~SELF).buff(hp=+2)
        return None


# ---------------------------------------------------------------- 148 Save Point / Refuse to Die

def _last_ally_died_this_turn(ctx):
    game, pid = ctx.game, ctx.source.controller_id
    for r in reversed(game.log):
        if r.turn != game.turn or r.turn_player_id != game.turn_player.id:
            break
        if isinstance(r, MonsterKilledResult) and r.monster.controller_id == pid:
            return r.monster
    return None


def _refuse_reward(ctx, quest, snap):
    if snap is None or snap.template.rarity is CardRarity.DETERMINATION:
        return None
    c = _new_card(ctx, snap.template.id)
    return RESOLVE_ENTITY(c.id).summon(), (5 if _me(ctx).hp <= 10 else 0)


@gartifact("148:0", rarity="TOKEN", goal=10,
           text="Goal: 10. After an ally monster dies, gain a counter. Reward: If it was non-DT, summon a copy of the monster that triggered this reward and reset this quest. If you have 10 or less HP, the quest resets with 5 counters.")
class RefuseToDie(QuestArtifact):
    @on_event(MonsterKilledResult)
    def on_monster_killed(self, res, game, **kwargs):
        if res.monster.controller_id != self.controller_id or not self.active:
            return None
        return _gain("148:0", 1, res.monster)


@gcard("148:1", cost=9, attack=8, hp=8, rarity="BASE_DETERMINATION",
       text="Quest: In the face of death, you _Refuse to Die_. Delay: Summon an exact copy of the last ally that died this turn with full HP.")
class SavePoint(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["148:0"][1]))
    magic = SELF.schedule_delay_effect()

    def _delay(ctx):
        snap = _last_ally_died_this_turn(ctx)
        if snap is None:
            return None
        return RESOLVE_ENTITY(_new_card(ctx, snap.template.id, snap).id).summon()
    delay = _script(_delay)


# ---------------------------------------------------------------- 17n Lancer / The Bad Guy / Splat

@gcard("17n:2", cost=3, rarity="DELTARUNE_TOKEN",
       text="Choose an enemy monster, deal 3 DMG to its adjacent monsters. Deal excess DMG as DMG to the chosen monster.")
class Splat(Spell):
    targets = ENEMY_MONSTERS
    magic = _hit_then_excess(lambda ctx: [(m, 3) for m in _adjacent(ctx)], lambda ctx: [_target(ctx)])


@gartifact("17n:0", rarity="TOKEN", goal=6,
           text="Goal: 6. Turn end: If you don't already have one, Program (2): Add a 2-cost {Spade} to your hand. Shock: Gain a counter. Reward: Add a {Splat} to your deck and reset this Quest.")
class TheBadGuy(QuestArtifact):
    spade: Var[Card] = Var(Card)
    turn_end = Check(COUNT(HAND & (TEMPLATE_NAME == "Spade")) == 0).to(
        Program(2).to(
            SetVar(var=spade, value=GENERATE_CARD("Spade"))
            >> spade.buff(cost=-1)
            >> spade.to_hand()
        )
    )
    shock = _gain("17n:0", 1)


@gcard("17n:1", cost=7, attack=4, hp=6, rarity="DELTARUNE_DETERMINATION",
       text="Quest: Become _The Bad Guy_!\nShock: If the spell was TOKEN, give a counter to _The Bad Guy_, otherwise, give a random TOKEN spell in your deck -1 cost.")
class GalleryLancer(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["17n:0"][1]))

    def _shock(ctx):
        spell = TRIGGER_CARD.eval_optional_one(ctx=ctx)
        if spell is not None and spell.template.rarity is CardRarity.TOKEN:
            return _gain_now(ctx, "17n:0", 1)
        return ((DECK & IS_SPELL & (RARITY == CardRarity.TOKEN)) >> RANDOM(1)).buff(cost=-1)
    shock = _script(_shock)


# ---------------------------------------------------------------- 10p Signery / Enchantery

_OPEN_ENEMY_SLOT = (ENEMY_SLOTS & EMPTY_SLOT & UNENCHANTED_SLOT) >> RANDOM(1)


@enchantment('gallery-enchantery', name="Enchantery", image=_art("10p:1"),
             description=uc("After a monster is played here, Program (2): Enchant a random empty and unenchanted enemy slot with _Enchantery_ and this effect expires.\nTurn end: Deal DMG to you equal to the amount of turns this has been active."))
class Enchantery(Enchantment):
    turn_end = SELF.update_enchantment_counter(+1) >> YOU.hit(SELF.counter)

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if not _played_here(self, res, game):
            return None
        return Program(2).to(
            _OPEN_ENEMY_SLOT.enchant(ENCHANTMENT_BY_NAME("Enchantery")) >> SELF.expire_enchantment()
        )


@gcard("10p:0", cost=4, attack=3, hp=3, rarity="DELTARUNE_EPIC",
       text="Magic: Enchant a random empty and unenchanted enemy slot with _Enchantery_.")
class Signery(Monster):
    magic = _OPEN_ENEMY_SLOT.enchant(ENCHANTMENT_BY_NAME("Enchantery"))


# ---------------------------------------------------------------- 11y Weather Duo / Sun / Rain

def _weather_flip(want, become, pick):
    """When a monster is played on this slot: the leftmost/rightmost ally `want` slot becomes `become`."""
    def handler(self, res, game, **kwargs):
        if not _played_here(self, res, game):
            return None

        def run(ctx):
            slots = [s for s in _slots(ctx, _me(ctx)) if _ench_name(ctx, s) == want]
            if slots:
                s = pick(slots, key=lambda s: s.pos)
                return RESOLVE_ENTITY(s.id).enchant(ENCHANTMENT_BY_NAME(become))
            return None
        return _script(run)
    return on_event(MonsterSummonedResult)(handler)


@enchantment('gallery-sun', name="Sun", image=_art("11y:1"),
             description=uc("When you play a monster here, enchant the leftmost ally _Rain_ slot with _Sun_. Turn end: If there is a monster here, deal 2 DMG to the monster in front of this. If there are no _Rain_ tiles left, this effect expires."))
class Sun(Enchantment):
    on_monster_summoned = _weather_flip("Rain", "Sun", min)
    turn_end = (
        Check(EXISTS(THIS_SLOT_MONSTER)).to(FRONT(THIS_SLOT_MONSTER).hit(2))
        >> Check(COUNT(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Rain")) == 0).to(SELF.expire_enchantment())
    )


@enchantment('gallery-rain', name="Rain", image=_art("11y:2"),
             description=uc("When you play a monster here, enchant the rightmost ally _Sun_ slot with _Rain_. Turn end: Give +1/+1 to the monster here. If there are no _Sun_ tiles left, this effect expires."))
class Rain(Enchantment):
    on_monster_summoned = _weather_flip("Sun", "Rain", max)
    turn_end = (
        THIS_SLOT_MONSTER.buff(attack=+1, hp=+1)
        >> Check(COUNT(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Sun")) == 0).to(SELF.expire_enchantment())
    )


@gcard("11y:0", cost=8, attack=6, hp=7, rarity="DELTARUNE_LEGENDARY", keywords=HASTE | TAUNT,
       text="Haste. Taunt. Magic: Enchant the left side of the board with _Sun_ and the right side with _Rain_.")
class WeatherDuo(Monster):
    magic = (
        (ALLY_SLOTS & (AttrValue('pos') <= 1)).enchant(ENCHANTMENT_BY_NAME("Sun"))
        >> (ALLY_SLOTS & (AttrValue('pos') >= 2)).enchant(ENCHANTMENT_BY_NAME("Rain"))
    )


# ---------------------------------------------------------------- 12d Shadow Mantle / Sword Route / Pixel Friend

@gcard("12d:2", cost=1, attack=2, hp=2, rarity="DELTARUNE_TOKEN", keywords=HASTE | DARKSPAWN,
       text="Haste. Darkspawn.")
class PixelFriendToken(Monster):
    pass


def _sword_reward(ctx, quest, info):
    room = MAX_HAND_SIZE - len(_me(ctx).hand.cards)
    eff = (GENERATE_CARD(_name("12d:2")).to_hand() * room) if room > 0 else NO_EFFECT
    if _foe(ctx).hp <= 15:
        eff = eff >> ALLY_MONSTERS.buff(attack=+1, hp=+2) >> (HAND & IS_MONSTER).buff(attack=+1, hp=+1)
    return eff, None


@gartifact("12d:0", rarity="TOKEN", goal=30,
           text="Goal: 30. After you deal excess DMG, gain that many counters (max. 5). Reward: Fill your hand with {Pixel Friends}. If your opponent has 15 or less HP, give all ally monsters +1/+2 and all monsters in your hand +1/+1.")
class SwordRoute(QuestArtifact):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if not self.active or (res.excess_damage or 0) <= 0 or not isinstance(res.source_id, int):
            return None
        src = game.entity(res.source_id)
        if getattr(src, 'controller_id', None) != self.controller_id:
            return None
        return _gain("12d:0", min(res.excess_damage, 5))


@gcard("12d:1", cost=10, attack=4, hp=4, rarity="DELTARUNE_LEGENDARY",
       text="Quest: Begin the _Sword Route_. Magic: Deal 6 DMG to an enemy monster. Deal the excess DMG to its adjacent monsters.")
class ShadowMantle(Monster):
    targets = ENEMY_MONSTERS
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["12d:0"][1]))
    magic = _hit_then_excess(lambda ctx: [(_target(ctx), 6)], _adjacent)


# ---------------------------------------------------------------- 12f The soul / THE ANGEL'S HEAVEN

def _angel_reward(ctx, quest, info):
    def heal(ctx2):
        for m in _me(ctx2).board.cards:
            if m.hp_missing > 0:
                yield RESOLVE_ENTITY(m.id).heal(m.hp_missing)
    eff = (
        ((BOARD | HAND | DECK) & IS_MONSTER).buff(attack=+1, hp=+1)
        >> ALLY_MONSTERS.remove_negative_effects()
        >> _script(heal)
        >> Check(EXISTS(DUSTPILE & IS_MONSTER)).to(
            ((DUSTPILE & IS_MONSTER) >> RANDOM(1) >> AS_TEMPLATES() >> GENERATE_CARD()).to_deck()
        )
    )
    return eff, 0


@gartifact("12f:0", rarity="TOKEN", goal=15,
           text="Goal: 15. After an ally _Support_ effect is trigger, gain a counter.  Reward: give every monster wherever they are +1/+1, remove every negatives effect of every ally monster and fully heal them, add a copy of a random monster in your dustpile in your deck then reset this quest")
class TheAngelsHeaven(QuestArtifact):
    @on_event(AbilityTriggeredResult)
    def on_ability(self, res, game, **kwargs):
        if not self.active or res.ability is not Ability.SUPPORT:
            return None
        if getattr(res.entity, 'controller_id', None) != self.controller_id:
            return None
        return _gain("12f:0", 1)


@gcard("12f:1", cost=1, attack=1, hp=1, rarity="DELTARUNE_DETERMINATION", keywords=TRANSPARENCY,
       statuses={DODGE: 5},
       text="_Dodge_ (5)\n_Transparency_, _Support_ : remove all negatives effects from the attacker.\n\n_Quest_ : _THE ANGEL'S HEAVEN_")
class TheSoul(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["12f:0"][1]))
    support = ATTACKER.remove_negative_effects()


# ---------------------------------------------------------------- 12k The SOUL

@gartifact("12k:0", rarity="LEGENDARY",
           text="At the start of the game, add a 0 Loop {Act Button} to your hand. If your starting deck only has only odd or even cost cards, disable your SOUL and gain an _upgraded version_ of it.")
class TheSOUL(Artifact):
    act: Var[Card] = Var(Card)
    game_start = (
        SetVar(var=act, value=GENERATE_CARD("ACT Button"))
        >> act.remove_status(LOOP)
        >> act.to_hand()
        >> _script(lambda ctx: _upgrade_soul(ctx))
    )


# The upgraded SOULs are the artifacts Frisk gives (the user, 2026-12-24).
_UPGRADED_SOULS = {'DETERMINATION': "Worn Dagger", 'BRAVERY': "Tough Glove", 'JUSTICE': "Empty Gun", 'KINDNESS': "Burnt Pan",
                   'PATIENCE': "Toy Knife", 'INTEGRITY': "Ballet Shoes", 'PERSEVERANCE': "Torn Notebook"}


def _upgrade_soul(ctx):
    me = _me(ctx)
    counterpart = _UPGRADED_SOULS.get(str(me.soul.definition_id).upper())
    costs = [ctx.game.content.cards.get(i).cost for i in me.starting_deck_card_ids]
    if counterpart is None or not costs or len({c % 2 for c in costs}) != 1:   # (0 is even)
        return None
    ctx.source.state['wz:soul_off'] = True

    def run():
        # DETERMINATION's own effect is the Save artifact (its soul gave it a moment ago): that goes quiet too.
        for a in list(me.artifacts):
            if me.soul.definition_id == 'DETERMINATION' and a.name == "Save" and a.active:
                yield RESOLVE_ENTITY(a.id).toggle_artifact(False)
        yield YOU.add_artifact(ARTIFACT_BY_NAME(counterpart))
    return run()


def _soul_is_off(player):
    """While The SOUL is active and upgraded your SOUL, the SOUL's own effect does nothing (like an Aura)."""
    return any(a.active and a.state.get('wz:soul_off') for a in player.artifacts)


# ---------------------------------------------------------------- 16l Mantle Holder / Become a HERO / The Shadow Mantle / Friendling

_HERO_SUMMONS = ("Pixel Kris", "White Cloak")


def _kill_excess(res, game, me):
    """Excess DMG when one of `me`'s monsters attacks and kills an enemy monster (else 0). Read from the
    combat damage (the attack result's own excess field stays 0)."""
    if res.kind is not DamageKind.COMBAT or not res.killed or game.turn_player.id != me:
        return 0
    if not isinstance(res.target, MonsterSnapshot) or res.target.controller_id == me or not isinstance(res.source_id, int):
        return 0
    if getattr(game.entity(res.source_id), 'controller_id', None) != me:
        return 0
    return max(0, res.excess_damage or 0)


@gartifact("16l:1", rarity="TOKEN",
           text="After an ally monster attacks and kills an enemy monster, gain a counter for all excess DMG dealt. Turn end: Draw a card and give it +1/+1 for every 3 counters this has and lose all counters. If this had 9+ counters, also give it Darkspawn. Shock: Add a {Friendling} to the enemy deck.")
class TheShadowMantle(Artifact):
    @on_event(EntityDamagedResult)
    def on_attack(self, res, game, **kwargs):
        n = _kill_excess(res, game, self.controller_id)
        return SELF.update_artifact_counter(n) if n > 0 and self.active else None

    def _turn_end(ctx):
        me, art = _me(ctx), ctx.source
        n = art.counter
        top = me.deck.cards[0] if me.deck.cards else None
        yield YOU.draw_next()
        if top is not None and top.zone is CardZone.HAND:
            if n >= 3:
                yield RESOLVE_ENTITY(top.id).buff(attack=n // 3, hp=n // 3)
            if n >= 9:
                yield RESOLVE_ENTITY(top.id).add_keyword(DARKSPAWN)
        if n > 0:
            yield SELF.update_artifact_counter(-n)
    turn_end = _script(_turn_end)
    shock = GENERATE_CARD(_name("16l:3"), controller=OPPONENT).to_deck(controller=OPPONENT)


@gartifact("16l:0", rarity="TOKEN", goal=35,
           text="Goal: 35. After an ally monster attacks and kills an enemy monster, gain a counter for all excess DMG dealt. After you summon {Pixel Kris} or {White Cloak} gain 5 counters. Reward: Equip _The Shadow Mantle_.")
class BecomeAHero(QuestArtifact):
    @on_event(EntityDamagedResult)
    def on_attack(self, res, game, **kwargs):
        n = _kill_excess(res, game, self.controller_id)
        return _gain("16l:0", n) if n > 0 and self.active else None

    @on_event(MonsterSummonedResult)
    def on_summoned(self, res, game, **kwargs):
        if not self.active or res.player_id != self.controller_id or res.monster.template.name not in _HERO_SUMMONS:
            return None
        return _gain("16l:0", 5)


@gcard("16l:3", cost=1, attack=2, hp=2, rarity="DELTARUNE_TOKEN", keywords=DARKSPAWN,
       text="Darkspawn. Magic: Draw a card (Except {Friendling}). Dust: If this was killed by an enemy monster, give it Candy.")
class Friendling(Monster):
    magic = Check(EXISTS(DECK & ~(TEMPLATE_NAME == "Friendling"))).to(
        YOU.draw((DECK & ~(TEMPLATE_NAME == "Friendling")).first())
    )
    dust = Check(EXISTS(KILLER & ENEMY_MONSTERS)).to(KILLER.add_keyword(CANDY))


_FRIENDLING_ON_TOP = GENERATE_CARD("Friendling", controller=OPPONENT).to_deck(controller=OPPONENT, pos='top')


@gcard("16l:2", cost=11, attack=7, hp=10, rarity="DELTARUNE_DETERMINATION", keywords=HASTE | DARKSPAWN,
       text="Haste. Darkspawn. Quest: _Become a HERO_. Magic and Turn start: Add a {Friendling} to the top of the enemy deck.")
class MantleHolder(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["16l:0"][1]))
    magic = _FRIENDLING_ON_TOP
    turn_start = _FRIENDLING_ON_TOP


_REWARDS = {
    "148:0": _refuse_reward,
    "17n:0": lambda ctx, q, info: ((CARD_BY_NAME(_name("17n:2")) >> GENERATE_CARD()).to_deck(), 0),
    "12d:0": _sword_reward,
    "12f:0": _angel_reward,
    "16l:0": lambda ctx, q, info: (YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["16l:1"][1])), None),
}


# ================================================================== batch 4 (2026-12-25)

def _new(key, **kw):
    """A new copy of one of these cards (by its own name, so a card of the game with that name isn't taken)."""
    return CARD_BY_NAME(_name(key)) >> GENERATE_CARD(**kw)


def _split_heal(amount, among=ALLY_MONSTERS):
    """Heal `amount` HP, 1 at a time, each to a random damaged one of `among`."""
    return For(amount, ((among & DAMAGED) >> RANDOM(1)).heal(1))


def _on_side(left, right):
    """Switch on a spell: by where its target stands (your or the enemy's 2 left slots / 2 right slots)."""
    return Check(TARGET.pos <= 1).to(left, else_=right)


def _copy_positive(of):
    """SELF gets every positive keyword `of` has."""
    out = NO_EFFECT
    for k in (TAUNT, CHARGE, HASTE, ARMOR, CANDY, TRANSPARENCY, INVULNERABLE, DARKSPAWN):
        step = Check(EXISTS(of & HAS_KEYWORD(k))).to(SELF.add_keyword(k))
        out = step if out is NO_EFFECT else out >> step
    return out


MAX_HP = AttrValue('max_hp')
_SPEARS = "Chasing Spears" + Z      # (the story pieces of the blocks branch have one with the plain name)

# Undertale / Undercards artifacts these cards name that the engine doesn't have.
@artifact(CHASING_SPEARS, name=_SPEARS, rarity=ArtifactRarity.TOKEN, image=ExistingImage("Chasing_Spears"), initial_counter=6,
          description="Starts with 6 counters. {{KW:TURN_START}}: Spend a counter. Summon a {{CARD:574|1}}. It attacks the lowest {{HP}} enemy.")
class ChasingSpears(Artifact):
    spear: Var[Card] = Var(Card)
    turn_start = Check(SELF.counter > 0).to(
        SELF.update_artifact_counter(-1)
        >> SetVar(var=spear, value=GENERATE_CARD("Spear"))
        >> spear.summon().to(spear.force_attack(ENEMIES >> MIN(HP)))
    )


@gcard("11m:0", cost=10, attack=7, hp=7, rarity="BASE_EPIC", keywords=TAUNT | ARMOR,
       text="Taunt. Armor. Magic: Invoke _Chasing Spears_. Give it a counter for each {Spear} not Generated by it in your dustpile.")
class GalleryArmoredUndyne(Monster):
    magic = (
        YOU.add_artifact(ARTIFACT_BY_NAME(_SPEARS))
        >> YOU.artifact(_SPEARS).update_artifact_counter(
            COUNT(DUSTPILE & (TEMPLATE_NAME == "Spear") & ~GENERATED_BY(YOU.artifact(_SPEARS))) - YOU.artifact(_SPEARS).counter
        )
    )


@gcard("11r:0", cost=5, attack=4, hp=4, rarity="BASE_RARE", keywords=TAUNT,
       text="Taunt. Turn end: Switch: [[Earn 1 G]] or [[Spend all your G. Summon a {Business Dude} with base stats equal to the amount of G spent.]]")
class BusinessDude(Monster):
    spent: Var[int] = Var(int, default=0)
    turn_end = Switch(
        left=YOU.earn_gold(1),
        right=Check(YOU.gold > 0).to(
            SetVar(var=spent, value=YOU.gold)
            >> YOU.spend_gold(spent)
            >> _new("11r:0").summon(attack=spent, hp=spent)
        ),
    )


@gcard("11s:0", cost=3, attack=1, hp=4, rarity="DELTARUNE_EPIC", keywords=DARKSPAWN,
       text="Darkspawn. BASE cards in your hand have -1 cost. Ally BASE monsters have Taunt and Darkspawn. Magic: Summon a {Migosp}.")
class SpawnOverseer(Monster):
    magic = GENERATE_CARD("Migosp").summon()
    wz_lends = (RARITY == BASE, TAUNT | DARKSPAWN)

    def iter_modifiers(self, game):
        if self.zone is not CardZone.BOARD:
            return
        yield IntModifier(
            kind=ModKind.COST, layer=CostLayer.ADD, source=self,
            description="BASE cards in your hand have -1 cost",
            applies=lambda q: (q.card.zone is CardZone.HAND and q.card.controller_id == self.controller_id
                               and q.card.rarity is CardRarity.BASE),
            apply=lambda cost, q: cost - 1,
        )


@gcard("11t:0", cost=10, attack=5, hp=4, rarity="DELTARUNE_LEGENDARY", keywords=TAUNT,
       text="Taunt. At the end of the opponents turn, Erase their hand. Turn end: Draw 7 cards.")
class JohnGTakis(Monster):
    turn_end = For(7, YOU.draw_next())

    @on_event(WZ27.TurnEnded)
    def on_turn_ended(self, res, game, **kwargs):
        if res.player_id == self.controller_id:
            return None
        return OPPONENT_HAND.erase()


@gcard("12m:0", cost=8, attack=4, hp=4, rarity="DELTARUNE_RARE", statuses={DODGE: 2},
       text="Dodge (2). After this loses a Dodge, deal its ATK as DMG to the monster in front of it.")
class ArcadeQueen(Monster):
    @on_event(DodgeConsumedResult)
    def on_dodge(self, res, game, **kwargs):
        if res.monster_id != self.id or self.zone is not CardZone.BOARD:
            return None
        return FRONT(SELF).hit(SELF.attack)


@gcard("12n:0", cost=3, rarity="DELTARUNE_RARE", soul_id="KINDNESS",
       text="Give a damaged ally monster at 1 HP Dodge (1) and Candy.")
class FirstAid(Spell):
    targets = ALLY_MONSTERS & DAMAGED & (HP == 1)
    magic = TARGET.set_status(DODGE, value=GREATEST(1, TARGET.status(DODGE))) >> TARGET.add_keyword(CANDY)


@gcard("12n:1", cost=3, rarity="DELTARUNE_RARE", soul_id="KINDNESS",
       text="Give a damaged ally monster at 2 HP or less Dodge (1) and Candy.")
class FirstAid2(Spell):
    targets = ALLY_MONSTERS & DAMAGED & (HP <= 2)
    magic = TARGET.set_status(DODGE, value=GREATEST(1, TARGET.status(DODGE))) >> TARGET.add_keyword(CANDY)


@gcard("12o:0", cost=4, rarity="DELTARUNE_RARE", soul_id="DETERMINATION",
       text="Add 2 {Dreams} to your hand.")
class IndominableHope(Spell):
    magic = GENERATE_CARD("Dream").to_hand() * 2


@gcard("12o:1", cost=3, rarity="DELTARUNE_RARE", soul_id="DETERMINATION",
       text="Add a {Dream} to your hand and the top of your deck.")
class IndominableHope2(Spell):
    magic = GENERATE_CARD("Dream").to_hand() >> GENERATE_CARD("Dream").to_deck(pos='top')


@gcard("12p:0", cost=3, rarity="DELTARUNE_EPIC", soul_id="PATIENCE",
       text="Shuffle the most expensive card in both hands to the bottom of the owners deck. Add a {Change of Winds} to both hands.")
class Twirl(Spell):
    magic = (
        (HAND >> MAX(COST)).to_deck(pos='bottom')
        >> (OPPONENT_HAND >> MAX(COST)).to_deck(pos='bottom')
        >> GENERATE_CARD("Change of Winds").to_hand()
        >> GENERATE_CARD("Change of Winds", controller=OPPONENT).to_hand()
    )


@gcard("12p:1", cost=2, rarity="DELTARUNE_EPIC", soul_id="PATIENCE",
       text="Shuffle a card in the enemy hand to the bottom of their deck. Add 2 {Change of Winds} to their hand.")
class Twirl2(Spell):
    magic = (
        (OPPONENT_HAND >> RANDOM(1)).to_deck(pos='bottom')
        >> GENERATE_CARD("Change of Winds", controller=OPPONENT).to_hand() * 2
    )


@gcard("12q:0", cost=5, rarity="DELTARUNE_EPIC", soul_id="BRAVERY",
       text="Choose an ally monster. It attacks the monster in front of it twice. If the target dies, attack the opponent instead.")
class Rushdown(Spell):
    targets = ALLY_MONSTERS
    foe: Var[Card] = Var(Card)
    magic = SetVar(var=foe, value=FRONT(TARGET)) >> Check(EXISTS(foe)).to(
        For(2, Check(EXISTS(foe & ENEMY_MONSTERS)).to(TARGET.force_attack(foe), else_=TARGET.force_attack(OPPONENT)))
    )


@gcard("12r:0", cost=2, rarity="DELTARUNE_RARE", soul_id="INTEGRITY",
       text="Summon an enemy {Blue Rose} to give all cards in your hand -1 cost.")
class FairPlay(Spell):
    magic = GENERATE_CARD("Blue Rose", controller=OPPONENT).summon(controller=OPPONENT).to(HAND.buff(cost=-1))


@gcard("12s:0", cost=3, rarity="DELTARUNE_RARE", soul_id="PERSEVERANCE",
       text="Summon a {Red Flower} for every enemy monster with KR.")
class Exploit(Spell):
    magic = For(COUNT(ENEMY_MONSTERS & HAS_KEYWORD(KR)), GENERATE_CARD("Red Flower").summon())


@gcard("12s:1", cost=3, rarity="DELTARUNE_RARE", soul_id="PERSEVERANCE",
       text="Summon a {Purple Flower} for every enemy monster with KR.")
class Exploit2(Spell):
    magic = For(COUNT(ENEMY_MONSTERS & HAS_KEYWORD(KR)), _new("12s:2").summon())


@gcard("12s:2", cost=3, attack=4, hp=3, rarity="DELTARUNE_TOKEN", keywords=KR, tribes=[Tribe.PLANT],
       text="KR. ITS PURPLE.")
class PurpleFlower(Monster):
    pass


@gcard("12t:0", cost=2, rarity="DELTARUNE_RARE", soul_id="JUSTICE",
       text="Paralyze an enemy monster. If it's damaged, give it Wanted and deal 2 DMG to it.")
class StopCriminell(Spell):
    targets = ENEMY_MONSTERS
    magic = TARGET.paralyze() >> Check(TARGET & DAMAGED).to(TARGET.add_keyword(WANTED) >> TARGET.hit(2))


@gcard("12t:1", cost=2, rarity="DELTARUNE_RARE", soul_id="JUSTICE",
       text="Both players draw a card. If the enemy drew a monster, Paralyze it and give it Wanted.")
class StopCriminell2(Spell):
    top: Var[Card] = Var(Card)
    magic = (
        YOU.draw_next()
        >> SetVar(var=top, value=OPPONENT_DECK.first())
        >> OPPONENT.draw_next()
        >> Check(EXISTS(top & OPPONENT_HAND & IS_MONSTER)).to(top.paralyze() >> top.add_keyword(WANTED))
    )


@gcard("13a:0", cost=7, attack=1, hp=3, rarity="DELTARUNE_EPIC", keywords=HASTE, statuses={LOOP: 1},
       text="Loop (1). Haste. Magic: Heal 2 HP to a random ally monster, deal 2 DMG to a random enemy monster, and set the copy's base stats to 0/2/3.")
class FireExtinguisher(Monster):
    magic = (
        (ALLY_MONSTERS >> RANDOM(1)).heal(2)
        >> (ENEMY_MONSTERS >> RANDOM(1)).hit(2)
        >> LOOP_COPY.set_base_stats(cost=0, attack=2, hp=3)
    )


@gartifact("139:0", rarity="TOKEN", text="Turn end and Turn start: Gain a counter. At 5 counters, spend them to deal 5 DMG to the player with the least combined ATK of their monsters.")
class Echo(Artifact):
    mine: Var[int] = Var(int, default=0)
    theirs: Var[int] = Var(int, default=0)
    _ring = SELF.update_artifact_counter(+1) >> Check(SELF.counter >= 5).to(
        SELF.update_artifact_counter(-5)
        >> SetVar(var=mine, value=SUM(ALLY_MONSTERS, ATTACK))
        >> SetVar(var=theirs, value=SUM(ENEMY_MONSTERS, ATTACK))
        >> Check(mine <= theirs).to(YOU.hit(5))
        >> Check(theirs <= mine).to(OPPONENT.hit(5))
    )
    turn_start = _ring
    turn_end = _ring


@gcard("139:1", cost=7, attack=4, hp=6, rarity="DELTARUNE_LEGENDARY", keywords=TRANSPARENCY,
       text="Transparency. Magic: Noises _Echo_ around you.")
class GersonStatue(Monster):
    magic = YOU.add_artifact(ARTIFACT_BY_NAME("Echo"))


@gcard("13c:0", cost=3, rarity="DELTARUNE_COMMON", soul_id="KINDNESS",
       text="Enchant a slot with _The Flames_ and heal 5 HP among all ally monsters. Give 3 random monsters in your hand +1/+1.")
class Campfire(Spell):
    targets = ALL_SLOTS
    magic = (
        TARGET.enchant(ENCHANTMENT_BY_NAME("The Flame"))
        >> _split_heal(5)
        >> ((HAND & IS_MONSTER) >> RANDOM(3)).buff(attack=+1, hp=+1)
    )


@gcard("13h:0", cost=5, attack=3, hp=4, rarity="DELTARUNE_RARE", keywords=TAUNT,
       text="Taunt. Turbo: Give the most expensive monster in the enemy hand +1 cost.")
class Jitterbuggerer(Monster):
    turbo = ((OPPONENT_HAND & IS_MONSTER) >> MAX(COST)).buff(cost=+1)


@gcard("144:0", cost=8, attack=3, hp=3, rarity="UTY_RARE", keywords=TRANSPARENCY,
       text="Transparency. Magic: Add a {Green Clover} to your hand. Give it +1/+1 for each other card in your hand.")
class Pedla(Monster):
    clover: Var[Card] = Var(Card)
    others: Var[int] = Var(int, default=0)
    magic = (
        SetVar(var=others, value=COUNT(HAND))
        >> SetVar(var=clover, value=GENERATE_CARD("Green Clover"))
        >> clover.to_hand().to(clover.buff(attack=others, hp=others))
    )


@gcard("143:0", cost=6, attack=7, hp=6, rarity="UTY_RARE",
       text="Magic: Add {Overheat} to both player's hands.")
class ClockRobot(Monster):
    magic = GENERATE_CARD("Overheat").to_hand() >> GENERATE_CARD("Overheat", controller=OPPONENT).to_hand()


@gcard("141:0", cost=5, attack=3, hp=2, rarity="UTY_COMMON", statuses={LOOP: 1},
       text="Loop (1). Magic: All allies with more ATK than HP gain +2 HP.")
class MrScreen(Monster):
    magic = (ALLY_MONSTERS & (ATTACK > HP)).buff(hp=+2)


@gcard("140:0", cost=5, attack=4, hp=4, rarity="UTY_COMMON",
       text="Magic: Send your hand to your deck. Draw cards equal to the amount of cards sent.")
class Jandroid(Monster):
    sent: Var[int] = Var(int, default=0)
    magic = SetVar(var=sent, value=COUNT(HAND)) >> HAND.to_deck() >> For(sent, YOU.draw_next())


@gcard("13y:0", cost=3, attack=2, hp=3, rarity="UTY_COMMON", keywords=HASTE,
       text="Haste. Dust: Heal 5 HP randomly split among all living ally monsters.")
class ShamblingMiner2(Monster):
    dust = _split_heal(5)


@gcard("13x:0", cost=3, attack=2, hp=3, rarity="UTY_COMMON", statuses={LOOP: 1},
       text="Loop (1). Magic: Give all damaged ally monsters +1 ATK.")
class Manta(Monster):
    magic = (ALLY_MONSTERS & DAMAGED).buff(attack=+1)


@gcard("13w:0", cost=2, attack=2, hp=2, rarity="UTY_BASE", keywords=TRANSPARENCY,
       text="Transparency.")
class Flier(Monster):
    pass


@gcard("13v:0", cost=9, attack=2, hp=8, rarity="UTY_EPIC",
       text="After an ally monster dies while killing an enemy monster, summon a {Gravity Granola} in the ally monster's place.")
class GalleryVendy(Monster):
    @on_event(AttackResolvedResult)
    def on_attack(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or not (res.attacker_dead and res.defender_dead):
            return None
        if not isinstance(game.entity(res.defender_id), Monster) or res.attacker.controller_id == res.defender.controller_id:
            return None
        ally = res.attacker if res.attacker.controller_id == self.controller_id else res.defender
        return _new("13v:1").summon(pos=ally.pos)


@gcard("13v:1", cost=3, attack=2, hp=1, rarity="UTY_TOKEN", keywords=CHARGE | INVULNERABLE,
       text="Charge. Invulnerable. Turn end: Die.")
class GravityGranola(Monster):
    turn_end = SELF.kill()


@gcard("13u:0", cost=6, attack=3, hp=3, rarity="UTY_COMMON",
       text="Magic: Enchant all enemy slots with _Coolant_ and draw 2 cards.")
class BobaDrinker(Monster):
    magic = ENEMY_SLOTS.enchant(ENCHANTMENT_BY_NAME("Coolant")) >> YOU.draw_next() * 2


@enchantment("gallery-coolant", name="Coolant", image=_art("13u:1"),
             description=uc("After a monster on this slot is killed by a spell or effect, give a random enemy monster +2 ATK and this effect expires."))
class Coolant(Enchantment):
    @on_event(MonsterKilledResult)
    def on_killed(self, res, game, **kwargs):
        if res.monster.slot_id != self.slot_id or res.cause is KillCause.COMBAT:
            return None
        return (ENEMY_MONSTERS >> RANDOM(1)).buff(attack=+2) >> SELF.expire_enchantment()


@gcard("14a:0", cost=6, attack=5, hp=5, rarity="BASE_RARE", keywords=HASTE,
       text="Haste. After this attacks and kills a monster, enchant a random enemy slot with _Blue Bones_.")
class CoolBone(Monster):
    @on_event(AttackResolvedResult)
    def on_attack(self, res, game, **kwargs):
        if res.attacker_id != self.id or not res.defender_dead or not isinstance(game.entity(res.defender_id), Monster):
            return None
        return (ENEMY_SLOTS >> RANDOM(1)).enchant(ENCHANTMENT_BY_NAME("Blue Bones"))


@gcard("14e:0", cost=5, attack=4, hp=4, rarity="UTY_EPIC",
       text="Magic: Make all enemy monsters Wanted. Add a {Quick Draw} to your hand.")
class Mooch(Monster):
    magic = ENEMY_MONSTERS.add_keyword(WANTED) >> GENERATE_CARD("Quick Draw").to_hand()


# ---------------------------------------------------------------- 14k the SWITCH soul

@soul(SWITCH_SOUL, name="Switch", image=_art("14k:13"),
      description="Every 2 turns, the first time you summon a monster: {{KW:SWITCH}}: Give it {{SWITCH_LEFT:1|+1 {{ATK}}}} or {{SWITCH_RIGHT:1|+1 {{HP}}}}.")
class SwitchSoul(Soul):
    done: StateVar[int] = StateVar(default=0)

    @on_event(MonsterSummonedResult)
    def on_summoned(self, res, game, **kwargs):
        if res.player_id != self.controller_id or game.turn_player.id != self.controller_id:
            return None
        if game.turn_player.turn % 2 == 1 or res.monster.pos is None:
            return None
        turn, new = game.turn_player.turn, RESOLVE_ENTITY(res.monster_id)
        return Check(SwitchSoul.done != turn).to(
            SetEntityState(state_var=SwitchSoul.done, value=turn)
            >> (new.buff(attack=+1) if res.monster.pos <= 1 else new.buff(hp=+1))
        )


@gcard("14k:0", cost=2, rarity="DELTARUNE_BASE", soul_id=SWITCH_SOUL,
       text="Halve an enemy monster's HP. Switch: Heal HP lost [[as HP to you]] or [[randomly split among all allies]].")
class Heartbreak(Spell):
    targets = ENEMY_MONSTERS
    lost: Var[int] = Var(int, default=0)
    magic = (
        SetVar(var=lost, value=TARGET.hp // 2)
        >> TARGET.buff(hp=-lost)
        >> _on_side(YOU.heal(lost), _split_heal(lost, ALLIES))
    )


@gcard("14k:1", cost=1, rarity="DELTARUNE_COMMON", soul_id=SWITCH_SOUL,
       text="Switch: Give an ally monster Wanted and [[+2 ATK]] or [[+2 HP]].")
class DateNight(Spell):
    targets = ALLY_MONSTERS
    magic = TARGET.add_keyword(WANTED) >> _on_side(TARGET.buff(attack=+2), TARGET.buff(hp=+2))


@gcard("14k:2", cost=2, rarity="DELTARUNE_COMMON", soul_id=SWITCH_SOUL,
       text="Silence the leftmost and rightmost enemy monsters.")
class Rejection(Spell):
    ends: Var[TargetSelector] = Var(TargetSelector)
    magic = (
        SetVar(var=ends, value=(ENEMY_MONSTERS >> LEFTMOST) | (ENEMY_MONSTERS >> RIGHTMOST))
        >> ends.silence()
    )


@gcard("14k:3", cost=3, rarity="DELTARUNE_COMMON", soul_id=SWITCH_SOUL,
       text="Halve an ally monsters ATK and HP. Switch: Give stats lost as buffs to a random [[other ally monster]] or [[monster in your hand]].")
class Cleave(Spell):
    targets = ALLY_MONSTERS
    atk: Var[int] = Var(int, default=0)
    life: Var[int] = Var(int, default=0)
    magic = (
        SetVar(var=atk, value=TARGET.attack // 2)
        >> SetVar(var=life, value=TARGET.hp // 2)
        >> TARGET.halve_stats(round_up=True, halve_cost=False)
        >> _on_side(
            ((ALLY_MONSTERS & ~TARGET) >> RANDOM(1)).buff(attack=atk, hp=life),
            ((HAND & IS_MONSTER) >> RANDOM(1)).buff(attack=atk, hp=life),
        )
    )


@gcard("14k:4", cost=3, rarity="DELTARUNE_RARE", soul_id=SWITCH_SOUL,
       text="Choose an ally monster. Add a copy of it to the enemy hand and a copy of the non-DT monster in front of it to your hand with -2 cost.")
class Maze(Spell):
    targets = ALLY_MONSTERS
    prize: Var[Card] = Var(Card)
    magic = (
        (TARGET >> COPY(controller=OPPONENT)).to_hand()
        >> Check(EXISTS(FRONT(TARGET) & NON_DT)).to(
            SetVar(var=prize, value=(FRONT(TARGET) & NON_DT) >> COPY())
            >> prize.to_hand()
            >> prize.buff(cost=-2)
        )
    )


@gcard("14k:5", cost=3, rarity="DELTARUNE_RARE", soul_id=SWITCH_SOUL,
       text="Choose a non-DT ally monster. Delay: Switch: If it is alive, halve its stats and summon an exact copy with [[Taunt]] or [[Dodge (1)]].")
class WarpedPerception(Spell):
    targets = ALLY_MONSTERS & NON_DT
    double: Var[Card] = Var(Card)
    magic = SELF.schedule_delay_effect()
    delay = Check(EXISTS(TARGET & ALLY_MONSTERS)).to(
        TARGET.halve_stats(round_up=True, halve_cost=False)
        >> SetVar(var=double, value=TARGET >> EXACT_COPY())
        >> double.summon().to(
            _on_side(double.add_keyword(TAUNT), double.set_status(DODGE, value=GREATEST(1, double.status(DODGE))))
        )
    )


@gcard("14k:6", cost=5, rarity="DELTARUNE_RARE", soul_id=SWITCH_SOUL,
       text="Switch: Turn an ally monster into a copy of the [[leftmost]] or [[rightmost]] non-DT monster in your hand (max. 7 cost). Program (1): Give it Haste.")
class Transition(Spell):
    targets = ALLY_MONSTERS
    become: Var[Card] = Var(Card)
    _fit = HAND & IS_MONSTER & NON_DT & (COST <= 7)
    magic = Check(EXISTS(_fit)).to(
        SetVar(var=become, value=TARGET)
        >> _on_side(
            SetVar(var=become, value=_fit.first() >> COPY()),
            SetVar(var=become, value=_fit.last() >> COPY()),
        )
        >> TARGET.turn_into(become)
        >> Program(1).to(become.add_keyword(HASTE)),
        else_=Program(1).to(TARGET.add_keyword(HASTE)),
    )


@gcard("14k:7", cost=3, rarity="DELTARUNE_RARE", soul_id=SWITCH_SOUL,
       text="Choose an ally monster. If it costs 4+ G, give it +2 HP and Taunt. Otherwise, give it +1 HP and Armor.")
class MeanFace(Spell):
    targets = ALLY_MONSTERS
    magic = Check(TARGET.cost >= 4).to(
        TARGET.buff(hp=+2) >> TARGET.add_keyword(TAUNT),
        else_=TARGET.buff(hp=+1) >> TARGET.add_keyword(ARMOR),
    )


@gcard("14k:12", cost=4, attack=1, hp=4, rarity="BASE_TOKEN",
       text="Dust: Release the caught monster and halve its stats.")
class SwitchDoors(Monster):
    freed: Var[Card] = Var(Card)
    dust = SELF.release_caught_card(var=freed).to(
        freed.summon(controller=freed.controller)
        >> freed.halve_stats(round_up=True, halve_cost=False)
    )


@gcard("14k:8", cost=4, rarity="BASE_RARE", statuses={LOOP: 1}, soul_id=SWITCH_SOUL,
       text="Loop (1). Summon {Switch Doors} that catches the highest ATK enemy monster. If this has no Loop, give it +2 HP.")
class ElusiveExclusive(Spell):
    doors: Var[Card] = Var(Card)
    magic = SetVar(var=doors, value=_new("14k:12")) >> doors.summon().to(
        doors.catch(ENEMY_MONSTERS >> MAX(ATTACK))
        >> Check(SELF.status(LOOP) == 0).to(doors.buff(hp=+2))
    )


@gcard("14k:9", cost=3, rarity="DELTARUNE_EPIC", soul_id=SWITCH_SOUL,
       text="Draw a non-TOKEN card. If it was a monster, give it +1 Dodge. Otherwise, give it +1 Loop.")
class Tearjerker(Spell):
    drawn: Var[Card] = Var(Card)
    magic = (
        SetVar(var=drawn, value=(DECK & NON_TOKEN).first())
        >> YOU.draw(drawn)
        >> Check(EXISTS(drawn & HAND)).to(
            Check(EXISTS(drawn & IS_MONSTER)).to(
                drawn.set_status(DODGE, value=drawn.status(DODGE) + 1),
                else_=drawn.set_status(LOOP, value=drawn.status(LOOP) + 1),
            )
        )
    )


@gcard("14k:10", cost=8, rarity="BASE_EPIC", soul_id=SWITCH_SOUL,
       text="Give all ally monsters +1 Dodge. They attack the monsters in front of them.")
class DanceBattle(Spell):
    each: Var[Card] = Var(Card)
    magic = (
        ForEach(ALLY_MONSTERS, var=each, effect=each.set_status(DODGE, value=each.status(DODGE) + 1))
        >> ForEach(ALLY_MONSTERS, var=each, effect=Check(EXISTS(each & ALLY_MONSTERS)).to(each.force_attack(FRONT(each))))
    )


@gcard("14k:11", cost=5, rarity="BASE_TOKEN", soul_id=SWITCH_SOUL, tribes=[Tribe.ROYAL_INVENTION],   # Alphys adds it to a Switch player's hand
       text="Choose a monster. Switch: Give all ally monsters [[+2 ATK and Haste]] or [[+3 HP and Taunt]].")
class RoyalSwitch(Spell):
    targets = ALL_MONSTERS
    magic = _on_side(
        ALLY_MONSTERS.buff(attack=+2) >> ALLY_MONSTERS.add_keyword(HASTE),
        ALLY_MONSTERS.buff(hp=+3) >> ALLY_MONSTERS.add_keyword(TAUNT),
    )


# ----------------------------------------------------------------

@gcard("14g:0", cost=6, attack=4, hp=5, rarity="DELTARUNE_RARE",
       text="Magic: Look at 3 random 2-cost cards and choose one. Delay: It's only free.")
class TakoyakiStand(Monster):
    found: Var[Card] = Var(Card)
    magic = YOU.choose(DISCOVER(COST == 2, NON_TOKEN, n=3)).to(
        SetVar(var=found, value=CHOICE_SELECTED)
        >> CHOICE_SELECTED.to_hand()
        >> SELF.schedule_delay_effect()
    )
    delay = (found & (HAND | DECK)).buff(cost=-2)


@gcard("159:0", cost=6, attack=6, hp=6, rarity="DELTARUNE_EPIC",
       text="Magic: TRIPLE an ally monster's ATK. It attacks the highest HP enemy monster, then Silence it.")
class Sword(Monster):
    targets = ALLY_MONSTERS
    magic = (
        TARGET.buff(attack=TARGET.attack * 2)
        >> Check(EXISTS(ENEMY_MONSTERS)).to(TARGET.force_attack(ENEMY_MONSTERS >> MAX(HP)))
        >> (TARGET & ALLY_MONSTERS).silence()
    )


@gcard("15g:0", cost=8, attack=7, hp=5, rarity="BASE_EPIC", keywords=ARMOR,
       text="Armor. Turn Start, Turn End, Shock, Support and Magic: Deal 1 DMG to everything.")
class BathBombs(Monster):
    _splash = (ALL_MONSTERS | ALL_PLAYERS).hit(1)
    magic = _splash
    turn_start = _splash
    turn_end = _splash
    shock = _splash
    support = _splash


@gcard("15f:0", cost=8, attack=6, hp=7, rarity="DELTARUNE_EPIC",
       text="Need: You spent at least 10 G last turn. Magic: Add 3 {Breaking Love} to your deck.")
class CardTreasure(Monster):
    need = SPENT_GOLD_LAST_TURN >= 10
    magic = GENERATE_CARD("Breaking Love").to_deck() * 3


@gcard("15e:0", cost=4, attack=3, hp=5, rarity="DELTARUNE_RARE",
       text="Delay: If this has HP buffs, give another random ally monster +2 HP and Candy.")
class TopBakerySweets(Monster):
    treat: Var[Card] = Var(Card)
    magic = SELF.schedule_delay_effect()
    delay = Check(EXISTS(SELF & BOARD) & (SELF.buffs.max_hp > 0)).to(
        SetVar(var=treat, value=(ALLY_MONSTERS & ~SELF) >> RANDOM(1))
        >> treat.buff(hp=+2)
        >> treat.add_keyword(CANDY)
    )


@gcard("11l:1", cost=5, attack=3, hp=6, rarity="UTY_EPIC", keywords=HASTE, tribes=[Tribe.PLANT],
       text="Haste. Bullseye: _Cycle_: Deal 2 DMG to [[the opponent]] or [[A random enemy monster]]. Delay: Heal 4 HP to this.")
class CowboyFlowey(Monster):
    shots: StateVar[int] = StateVar(default=0)
    magic = SELF.schedule_delay_effect()
    bullseye = SetEntityState(state_var=shots, value=shots + 1) >> Check(shots % 2 == 1).to(
        OPPONENT.hit(2),
        else_=(ENEMY_MONSTERS >> RANDOM(1)).hit(2),
    )
    delay = SELF.heal(4)


@gcard("11f:0", cost=3, attack=3, hp=3, rarity="DELTARUNE_RARE", keywords=KR,
       text="KR. Magic: Give a monster KR. It attacks this.")
class Virus3(Monster):
    targets = ALL_MONSTERS
    magic = TARGET.add_keyword(KR) >> TARGET.force_attack(SELF)


@gcard("12a:0", cost=5, attack=3, hp=7, rarity="BASE_EPIC", keywords=TAUNT, tribes=[Tribe.PLANT],
       text="Taunt. Magic: Deal 1 DMG to all other monsters. Gain +1 ATK for each one killed.")
class BurningTree(Monster):
    before: Var[int] = Var(int, default=0)
    _kills = COUNT(MONSTERS_DIED(killer=SELF))
    magic = (
        SetVar(var=before, value=_kills)
        >> (ALL_MONSTERS & ~SELF).hit(1)
        >> SELF.buff(attack=_kills - before)
    )


@gcard("12c:0", cost=3, attack=3, hp=3, rarity="DELTARUNE_RARE", tribes=[Tribe.PLUG],
       text="Magic: Attack the monster in front of this. If it survived, give it -2 ATK.")
class WallPlugChain(Monster):
    foe: Var[Card] = Var(Card)
    magic = SetVar(var=foe, value=FRONT(SELF)) >> Check(EXISTS(foe)).to(
        SELF.force_attack(foe) >> (foe & ENEMY_MONSTERS).buff(attack=-2)
    )


@gcard("12j:0", cost=7, attack=8, hp=6, rarity="DELTARUNE_LEGENDARY", keywords=DISARMED,
       text="Disarmed. Support: Gain -1/-1 to give the target -3 ATK.")
class Queenriel(Monster):
    support = Check(EXISTS(DEFENDER & ENEMY_MONSTERS)).to(
        SELF.buff(attack=-1, hp=-1) >> DEFENDER.buff(attack=-3)
    )


@gcard("13p:0", cost=4, attack=3, hp=6, rarity="DELTARUNE_RARE",
       text="Magic: Trigger a random Magic effect.")
class Tao(Monster):
    magic = WZ27.RandomMagic()


@gcard("13s:0", cost=9, attack=5, hp=6, rarity="BASE_EPIC", keywords=TAUNT,
       text="Taunt. Magic: Silence an enemy monster, then deal 3 DMG to all other enemy monsters.")
class MrSunshine(Monster):
    targets = ENEMY_MONSTERS
    magic = TARGET.silence() >> (ENEMY_MONSTERS & ~TARGET).hit(3)


@gcard("14b:0", cost=3, attack=3, hp=4, rarity="UTY_RARE", keywords=TAUNT,
       text="Taunt. Magic: Add a {Red Flower} to your hand for each enemy monster.")
class Rosa(Monster):
    magic = For(COUNT(ENEMY_MONSTERS), GENERATE_CARD("Red Flower").to_hand())


def _attack_all(of, each):
    """SELF attacks each of these in turn, for as long as it lives."""
    return ForEach(of, var=each, effect=Check(EXISTS(SELF & BOARD) & EXISTS(each & ALL_MONSTERS)).to(SELF.force_attack(each)))


@gcard("14c:0", cost=4, attack=3, hp=4, rarity="UTY_EPIC",
       text="Magic: This attacks all monsters with negative effects. Bullseye: Heal 2 HP to you.")
class Ed(Monster):
    each: Var[Card] = Var(Card)
    magic = _attack_all(ALL_MONSTERS & HAS_NEGATIVE_EFFECTS & ~SELF, each)
    bullseye = YOU.heal(2)


@gcard("14d:0", cost=9, attack=3, hp=2, rarity="UTY_EPIC", keywords=TAUNT,
       text="Taunt. Magic: Summon 2 {Frost Igloos} and Silence them. Dust: Remove all negative effects from ally {Frost Igloos}.")
class DeltaRock(Monster):
    igloo: Var[Card] = Var(Card)
    magic = For(2, SetVar(var=igloo, value=GENERATE_CARD("Frost Igloo")) >> igloo.summon().to(igloo.silence()))
    dust = (ALLY_MONSTERS & (TEMPLATE_NAME == "Frost Igloo")).remove_negative_effects()


@gcard("15d:0", cost=2, attack=2, hp=2, rarity="UTY_COMMON",
       text="Magic: Draw a card. If played on the left, [[give it -1 cost and make this Wanted]].")
class BountyBoard(Monster):
    top: Var[Card] = Var(Card)
    magic = SetVar(var=top, value=DECK.first()) >> YOU.draw_next() >> Switch(
        left=(top & HAND).buff(cost=-1) >> SELF.add_keyword(WANTED),
        right=NO_EFFECT,
    )


@gcard("16j:0", cost=4, attack=5, hp=4, rarity="DELTARUNE_RARE",
       text="Magic: Deal DMG to a monster for each non-TOKEN monster that died this turn.")
class HexFlame(Monster):
    targets = ALL_MONSTERS
    magic = TARGET.hit(COUNT(MONSTERS_DIED(scope=THIS_TURN) & (RARITY != CardRarity.TOKEN)))


@gcard("174:0", cost=6, attack=3, hp=5, rarity="DELTARUNE_RARE",
       text="Turn Start: Add a 0 cost {Pie} to your hand and deck and Silence this.")
class DinerMenu(Monster):
    pie: Var[Card] = Var(Card)
    _free = SetVar(var=pie, value=GENERATE_CARD("Pie")) >> pie.set_stats(cost=0)
    turn_start = _free >> pie.to_hand() >> _free >> pie.to_deck() >> SELF.silence()


@gcard("175:0", cost=4, attack=5, hp=4, rarity="DELTARUNE_EPIC",
       text="Delay: Add a copy of every BASE monster that died this turn to your deck with -1/-1/-1 (min. 1 HP).")
class RecyclingBin(Monster):
    scraps: Var[TargetSelector] = Var(TargetSelector)
    magic = SELF.schedule_delay_effect()
    delay = (
        SetVar(var=scraps, value=(MONSTERS_DIED(scope=THIS_TURN) & (RARITY == BASE)) >> AS_TEMPLATES() >> GENERATE_CARD())
        >> scraps.buff(cost=-1, attack=-1, hp=-1, min_hp=1)
        >> scraps.to_deck()
    )


@gcard("17c:0", cost=7, attack=5, hp=5, rarity="DELTARUNE_LEGENDARY",
       text="Magic: Switch: Clear all enchantments on the board. For each enchantment cleared, give all ally monsters in your [[board]] or [[hand]] +1/+1.")
class LaninoAndElnina(Monster):
    cleared: Var[int] = Var(int, default=0)
    magic = (
        SetVar(var=cleared, value=COUNT(ALL_ENCHANTMENTS))
        >> ALL_ENCHANTMENTS.remove_enchantment()
        >> Switch(
            left=ALLY_MONSTERS.buff(attack=cleared, hp=cleared),
            right=(HAND & IS_MONSTER).buff(attack=cleared, hp=cleared),
        )
    )


@gcard("176:0", cost=4, attack=4, hp=3, rarity="DELTARUNE_COMMON", keywords=CANDY,
       text="Candy. Dust: Give a random ally monster Candy.")
class PixelMonster(Monster):
    dust = (ALLY_MONSTERS >> RANDOM(1)).add_keyword(CANDY)


@gartifact("16v:0", rarity="TOKEN", counter=2, text="You take 1 less damage and your cards cost 1 less. Turn Start: Set counters to 2. Whenever you play a card with 2+ base cost, spend a counter. At 0 counters, you can no longer play cards.")
class DefensiveProtocol(Artifact):
    wz_locks_cards = SELF.counter <= 0
    turn_start = SELF.update_artifact_counter(2 - SELF.counter)

    @on_event(CardPlayedResult)
    def on_played(self, res, game, **kwargs):
        if not self.active or res.player_id != self.controller_id or res.card.base.cost <= 1 or self.counter <= 0:
            return None
        return SELF.update_artifact_counter(-1)

    def iter_modifiers(self, game):
        if not self.active:
            return
        yield IntModifier(
            kind=ModKind.DAMAGE, layer=DamageLayer.ADD, source=self, description="You take 1 less DMG",
            applies=lambda q: isinstance(q.target, Player) and q.target.id == self.controller_id,
            apply=lambda damage, q: damage - 1,
        )
        yield IntModifier(
            kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="Your cards cost 1 less",
            applies=lambda q: q.card.zone is CardZone.HAND and q.card.controller_id == self.controller_id,
            apply=lambda cost, q: cost - 1,
        )


@gcard("16v:1", cost=8, attack=6, hp=8, rarity="UTY_LEGENDARY", keywords=TAUNT | ARMOR,
       text="Taunt. Armor. Delay: Activate the _DEFENS1VE PR0TOC0L_.")
class AxisModel14(Monster):
    magic = SELF.schedule_delay_effect()
    delay = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["16v:0"][1]))


@gcard("17f:0", cost=4, rarity="DELTARUNE_RARE", soul_id="PERSEVERANCE",
       text="Kill a monster with half or less its max HP. If it is non-DT, Program (2): add a copy of it to your hand.")
class Pacify(Spell):
    targets = ALL_MONSTERS & (HP * 2 <= MAX_HP)
    magic = TARGET.kill() >> Check(EXISTS(TARGET & NON_DT)).to(Program(2).to((TARGET >> COPY()).to_hand()))


@gcard("17u:0", cost=6, attack=4, hp=4, rarity="DELTARUNE_EPIC", keywords=DARKSPAWN | DISARMED,
       text="Darkspawn. Disarmed. This takes no DMG while attacking. Support: Attack the target, then gain -1/-1.")
class TitanEye(Monster):
    busy: StateVar[bool] = StateVar(default=False)
    support = Check(busy == False).to(   # noqa: E712 (two Titan Eyes would answer each other's attack for ever)
        SetEntityState(state_var=busy, value=True)
        >> SELF.force_attack(DEFENDER)
        >> SetEntityState(state_var=busy, value=False)
        >> (SELF & BOARD).buff(attack=-1, hp=-1)
    )

    def iter_modifiers(self, game):
        if self.zone is not CardZone.BOARD:
            return
        yield IntModifier(
            kind=ModKind.DAMAGE, layer=DamageLayer.PREVENT, source=self, description="Takes no DMG while attacking",
            applies=lambda q: q.target is self and q.combat_attacker is self,
            apply=lambda damage, q: 0,
        )


@gcard("17t:0", cost=7, attack=4, hp=5, rarity="UTY_EPIC", keywords=TRANSPARENCY,
       text="Transparency. Magic: Equip _Preservation_ and set it to 3 counters. Turn start: Draw a card and give it -2 cost.")
class MailWhale(Monster):
    top: Var[Card] = Var(Card)
    magic = (
        YOU.add_artifact(ARTIFACT_BY_NAME("Preservation"))
        >> YOU.artifact("Preservation").update_artifact_counter(3 - YOU.artifact("Preservation").counter)
    )
    turn_start = SetVar(var=top, value=DECK.first()) >> YOU.draw_next() >> (top & HAND).buff(cost=-2)


@gcard("186:0", cost=3, attack=5, hp=3, rarity="DELTARUNE_RARE", keywords=HASTE,
       text="Haste. Whenever this deals DMG to a monster, deal excess DMG to you.")
class TheWarrior(Monster):
    @on_event(EntityDamagedResult)
    def on_damage(self, res, game, **kwargs):
        if res.source_id != self.id or not isinstance(game.entity(res.target_id), Monster) or res.excess_damage <= 0:
            return None
        return YOU.hit(res.excess_damage)


@gcard("187:0", cost=2, rarity="DELTARUNE_EPIC", soul_id="KINDNESS",
       text="Look at the enemy hand and choose a monster (max. EPIC) to Silence. Give it +1/+2.")
class Spook(Spell):
    magic = YOU.choose(OPPONENT_HAND & IS_MONSTER & (RARITY <= EPIC)).to(
        CHOICE_SELECTED.silence() >> CHOICE_SELECTED.buff(attack=+1, hp=+2)
    )


@gcard("188:0", cost=3, rarity="DELTARUNE_EPIC", soul_id="DETERMINATION",
       text="Enchant an empty enemy slot with _Purple Tile_.")
class Recruiter(Spell):
    targets = ENEMY_SLOTS & EMPTY_SLOT
    magic = TARGET.enchant(ENCHANTMENT_BY_NAME("Purple Tile"))


@gcard("18b:0", cost=4, rarity="DELTARUNE_EPIC", soul_id="BRAVERY",
       text="Give an ally monster +1/+1. It takes 2 less DMG from all sources.")
class Overcome(Spell):
    targets = ALLY_MONSTERS
    magic = TARGET.buff(attack=+1, hp=+1) >> WZ27.TakeLess(target=TARGET, amount=2)


@gcard("18c:0", cost=7, rarity="DELTARUNE_EPIC", soul_id="INTEGRITY",
       text="In your hand this costs 1 less for each unique card played this turn. Give all ally monsters +2/+2.")
class GalleryHymn(Spell):
    magic = ALLY_MONSTERS.buff(attack=+2, hp=+2)

    def iter_modifiers(self, game):
        if self.zone is not CardZone.HAND:
            return
        n = len({r.card.template.id for r in game.log_by_type.get(CardPlayedResult, ()) if r.player_id == self.controller_id
                 and r.turn == game.turn and r.turn_player_id == game.turn_player.id})
        yield IntModifier(
            kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="In your hand this costs 1 less for each unique card played this turn",
            applies=lambda q: q.card is self, apply=lambda cost, q: cost - n,
        )


@gcard("18d:0", cost=4, rarity="DELTARUNE_EPIC", soul_id="PERSEVERANCE",
       text="Heal 5 HP to a damaged monster and give it KR. Give it -1/-1 for each HP not healed.")
class BitterTear(Spell):
    targets = ALL_MONSTERS & DAMAGED
    short: Var[int] = Var(int, default=0)
    magic = (
        SetVar(var=short, value=GREATEST(0, 5 - TARGET.hp_missing))
        >> TARGET.heal(5)
        >> TARGET.add_keyword(KR)
        >> TARGET.buff(attack=-short, hp=-short)
    )


@gcard("18j:0", cost=1, rarity="DELTARUNE_EPIC", soul_id="PATIENCE",
       text="Shuffle an {Insight} to your deck. Program (1): Add another to your hand.")
class Study(Spell):
    magic = _new("18j:1").to_deck() >> Program(1).to(_new("18j:1").to_hand())


@gcard("18j:1", cost=1, rarity="DELTARUNE_TOKEN",
       text="Draw up to 2 cards.")
class Insight(Spell):
    magic = DrawUpTo(2)


@gcard("18l:0", cost=5, attack=3, hp=4, rarity="UTY_EPIC",
       text="Shock: Summon a {Honeydew Coffee}. Program (2): Summon a {G.B Bear} instead.")
class HoneydewVendor(Monster):
    program = NO_EFFECT   # (the Program icon)
    # (with a full board nothing can be summoned, so no G is spent)
    shock = Check(EXISTS(ALLY_SLOTS & EMPTY_SLOT)).to(
        Program(2).to(_new("18l:2").summon(), else_=_new("18l:1").summon())
    )


@gcard("18l:1", cost=1, attack=1, hp=2, rarity="UTY_TOKEN", keywords=TRANSPARENCY,
       text="Transparency")
class HoneydewCoffee(Monster):
    pass


@gcard("18l:2", cost=3, attack=4, hp=5, rarity="UTY_TOKEN", keywords=TAUNT,
       text="Taunt. Dust: Draw a spell and give it +2 cost.")
class GBBear(Monster):
    found: Var[Card] = Var(Card)
    dust = SetVar(var=found, value=(DECK & IS_SPELL).first()) >> YOU.draw(found) >> (found & HAND).buff(cost=+2)


@gcard("18r:0", cost=9, attack=7, hp=7, rarity="DELTARUNE_LEGENDARY",
       text="Starwalker. Need: Your deck contains no non-Generated duplicates and you have 7+ rarities in your dustpile. Magic: Give all allies on board and in your hand +3/+3 and Haste.")
class TheFinal(Monster):
    _own = DECK & NON_GENERATED
    need = (COUNT(_own) == COUNT_DISTINCT(_own, TEMPLATE_ID)) & (COUNT_DISTINCT(DUSTPILE, RARITY) >= 7)
    _all = ALLY_MONSTERS | (HAND & IS_MONSTER)
    magic = _all.buff(attack=+3, hp=+3) >> _all.add_keyword(HASTE)


@gcard("18i:0", cost=3, rarity="DELTARUNE_EPIC", soul_id="JUSTICE",
       text="Look at 5 random unique spells of a different SOUL costing equal or less than this and choose one to cast. Gain G equal to how much less the chosen spell costed.")
class Wizardry(Spell):
    pick: Var[Card] = Var(Card)
    saved: Var[int] = Var(int, default=0)
    magic = YOU.choose(
        DISCOVER(IS_SPELL, NON_TOKEN, CARD_SOUL != None, CARD_SOUL != PLAYER_SOUL(YOU), COST <= SELF.cost, n=5)   # noqa: E711
    ).to(
        SetVar(var=pick, value=CHOICE_SELECTED)
        >> SetVar(var=saved, value=SELF.cost - pick.cost)
        >> Cast(card=pick, controller=YOU)
        >> Check(saved > 0).to(YOU.earn_gold(saved))
    )


@gcard("18z:0", cost=7, attack=7, hp=7, rarity="BASE_EPIC", keywords=ARMOR,
       text="Armor. Turn end: Lose -2/-1.\nDust: Give a random enemy monster this cards stat debuffs (Min. 1 HP). Program (1): Repeat.")
class MeltingUndyne(Monster):
    program = NO_EFFECT   # (the Program icon)
    foe: Var[Card] = Var(Card)
    _melt = SetVar(var=foe, value=ENEMY_MONSTERS >> RANDOM(1)) >> Check(EXISTS(foe)).to(
        foe.buff(attack=LEAST(0, SELF.buffs.attack), hp=GREATEST(LEAST(0, SELF.buffs.max_hp), 1 - foe.hp))
    )
    turn_end = SELF.buff(attack=-2, hp=-1)
    dust = _melt >> Program(1).to(_melt)


@gcard("194:0", cost=3, attack=3, hp=2, rarity="DELTARUNE_EPIC",
       text="Magic: Deal DMG to a monster equal to the amount of cards you have drawn this turn.")
class AquaKris2(Monster):
    targets = ALL_MONSTERS
    magic = TARGET.hit(COUNT(CARDS_DRAWN(scope=THIS_TURN)))


@gcard("194:1", cost=4, attack=3, hp=3, rarity="DELTARUNE_EPIC",
       text="Shock: Deal 3 DMG to the lowest HP enemy monster and lose this Shock.\nBullseye: Draw a card and regain this Shock.")
class YellowKris(Monster):
    shock = SELF.toggle_ability(SHOCK, False) >> (ENEMY_MONSTERS >> MIN(HP)).hit(3)
    bullseye = YOU.draw_next() >> SELF.toggle_ability(SHOCK, True)


@gcard("194:2", cost=5, attack=2, hp=6, rarity="DELTARUNE_EPIC", keywords=CANDY,
       text="Candy.\n When this card heals HP, give the HP it healed to the lowest HP ally (except {Heal Prayer Kris}).")
class HealPrayerKris(Monster):
    _lowest = (YOU | (ALLY_MONSTERS & (TEMPLATE_NAME != "Heal Prayer Kris"))) >> MIN(HP)

    @on_event(EntityHealedResult)
    def on_healed(self, res, game, **kwargs):
        if res.target_id != self.id or res.amount <= 0 or self.zone is not CardZone.BOARD:
            return None
        return HealPrayerKris._lowest.buff(hp=res.amount)

    @on_event(WZ27.CandyHealed)
    def on_candy(self, res, game, **kwargs):
        if res.monster_id != self.id or self.zone is not CardZone.BOARD:
            return None
        return HealPrayerKris._lowest.buff(hp=res.amount)


@gcard("194:3", cost=6, attack=4, hp=4, rarity="DELTARUNE_EPIC",
       text="Magic: Erase a card in your hand to trigger this card's Dust.\nDust: Deal 4 DMG to the highest HP enemy monster.")
class RudeBusterKris(Monster):
    magic = YOU.choose(HAND).to(CHOICE_SELECTED.erase() >> SELF.trigger_ability(DUST))
    dust = (ENEMY_MONSTERS >> MAX(HP)).hit(4)


@gcard("196:0", cost=4, attack=3, hp=5, rarity="DELTARUNE_RARE",
       text="Magic: Choose a card in your hand to catch. Dust: Release it to your hand and draw a copy of it.")
class WigPlug(Monster):
    wig: Var[Card] = Var(Card)
    magic = YOU.choose(HAND).to(SELF.catch(CHOICE_SELECTED))
    dust = SELF.release_caught_card(var=wig).to(
        wig.to_hand() >> YOU.draw((DECK & (TEMPLATE_ID == wig.template_id)).first())
    )


@gcard("196:1", cost=4, attack=2, hp=3, rarity="DELTARUNE_EPIC", keywords=HASTE,
       text="Haste. Magic: Catch an ally plug to gain its ATK. Dust: Release it.")
class WallPlugChain2(Monster):
    targets = ALLY_MONSTERS & HAS_TRIBE(Tribe.PLUG)
    power: Var[int] = Var(int, default=0)
    freed: Var[Card] = Var(Card)
    magic = SetVar(var=power, value=TARGET.attack) >> SELF.catch(TARGET).to(SELF.buff(attack=power))
    dust = SELF.release_caught_card(var=freed).to(freed.summon(controller=freed.controller))


@gcard("197:0", cost=9, attack=9, hp=8, rarity="BASE_RARE",
       text="Magic: Attack all other ally monsters. Attack all enemy monsters.")
class MrSunshine2(Monster):
    each: Var[Card] = Var(Card)
    magic = _attack_all(ALLY_MONSTERS & ~SELF, each) >> _attack_all(ENEMY_MONSTERS, each)


@gcard("19b:0", cost=2, attack=2, hp=2, rarity="UTY_COMMON", tribes=[Tribe.PLANT],
       text="Magic: Deal 1 DMG. Bullseye: Draw a card.")
class ShootingBud(Monster):
    targets = ALLIES | ENEMIES
    magic = TARGET.hit(1)
    bullseye = YOU.draw_next()


@gcard("19d:0", cost=9, attack=6, hp=5, rarity="DELTARUNE_EPIC",
       text="Magic: Fully heal a non-DT monster. Summon a copy of it with Haste and ATK and HP equal to the amount healed.")
class RangerRalsei(Monster):
    targets = ALL_MONSTERS & NON_DT
    healed: Var[int] = Var(int, default=0)
    double: Var[Card] = Var(Card)
    magic = SetVar(var=healed, value=TARGET.hp_missing) >> Check(healed > 0).to(
        TARGET.heal(healed)
        >> SetVar(var=double, value=TARGET >> COPY())
        >> double.summon(attack=healed, hp=healed).to(double.add_keyword(HASTE))
    )


@gcard("19i:0", cost=4, attack=4, hp=2, rarity="DELTARUNE_RARE", keywords=HASTE,
       text="Haste. Dust: Draw a monster and give it this cards stat buffs.")
class KrisManual(Monster):
    found: Var[Card] = Var(Card)
    dust = (
        SetVar(var=found, value=(DECK & IS_MONSTER).first())
        >> YOU.draw(found)
        >> (found & HAND).buff(attack=GREATEST(0, SELF.buffs.attack), hp=GREATEST(0, SELF.buffs.max_hp))
    )


@gcard("19j:0", cost=5, attack=3, hp=3, rarity="DELTARUNE_RARE", statuses={LOOP: 1},
       text="Loop (1). Magic: Draw a Turbo monster, send it to your deck, then draw it again.")
class Casette(Monster):
    tape: Var[Card] = Var(Card)
    magic = (
        SetVar(var=tape, value=(DECK & IS_MONSTER & HAS_ABILITY(TURBO)).first())
        >> YOU.draw(tape)
        >> (tape & HAND).to_deck()
        >> YOU.draw(tape & DECK)
    )


@gcard("19k:0", cost=3, attack=3, hp=4, rarity="DELTARUNE_RARE",
       text="After you summon a BASE or COMMON monster, add a {Jigsaw Piece} to your deck. Delay: Silence this.")
class JigsawJoe(Monster):
    magic = SELF.schedule_delay_effect()
    delay = (SELF & BOARD).silence()

    @on_event(MonsterSummonedResult)
    def on_summoned(self, res, game, **kwargs):
        if res.player_id != self.controller_id or res.monster.template.rarity not in (CardRarity.BASE, CardRarity.COMMON):
            return None
        return _new("19k:1").to_deck()


@gcard("19k:1", cost=1, rarity="DELTARUNE_TOKEN",
       text="Give a monster in your hand +1/+1. Give it another +1/+1 for each other {Jigsaw Piece} you've cast this game.")
class JigsawPiece(Spell):
    targets = HAND & IS_MONSTER
    _cast = COUNT(SPELLS_CAST() & (TEMPLATE_NAME == "Jigsaw Piece"))
    magic = TARGET.buff(attack=1 + _cast, hp=1 + _cast)


@gcard("19t:0", cost=5, attack=3, hp=6, rarity="UTY_EPIC",
       text="Turbo: Give a random enemy monster -1/-1 and add a {Mail} to your deck. Magic: Look at the top 3 cards in your deck and choose one. If it's a Turbo card, draw it.")
class MailWhale2(Monster):
    turbo = (ENEMY_MONSTERS >> RANDOM(1)).buff(attack=-1, hp=-1) >> _new("19t:1").to_deck()
    magic = YOU.choose(DECK.top(3)).to(YOU.draw(CHOICE_SELECTED & HAS_ABILITY(TURBO)))


@gcard("19t:1", cost=0, rarity="UTY_TOKEN",
       text="Turbo: Erase this and draw a card. Give a random ally monster +1/+1.")
class Mail(Spell):
    turbo = SELF.erase() >> YOU.draw_next() >> (ALLY_MONSTERS >> RANDOM(1)).buff(attack=+1, hp=+1)


# ---------------------------------------------------------------- 19u spells of two souls (their souls are named in their text)

@gcard("19u:0", cost=1, rarity="DELTARUNE_RARE", soul_id=WZ27.MultiSoul("PATIENCE", ("PATIENCE", "PERSEVERANCE")),
       text="PATIENCE PERSEVERANCE \nSend the 3 rightmost cards in the enemy hand to the top of their deck. Delay: Add 2 {Change of Winds} to the opponent's hand.")
class Squeme(Spell):
    magic = For(3, OPPONENT_HAND.last().to_deck(pos='top')) >> SELF.schedule_delay_effect()
    delay = GENERATE_CARD("Change of Winds", controller=OPPONENT).to_hand() * 2


@gcard("19u:1", cost=3, rarity="DELTARUNE_RARE", soul_id=WZ27.MultiSoul("KINDNESS", ("KINDNESS", "BRAVERY")),
       text="KINDNESS BRAVERY \nHeal 5 HP to a damaged monster. Summon a monster with cost equal to excess HP healed.")
class GrandMeal(Spell):
    targets = ALL_MONSTERS & DAMAGED
    extra: Var[int] = Var(int, default=0)
    magic = (
        SetVar(var=extra, value=GREATEST(0, 5 - TARGET.hp_missing))
        >> TARGET.heal(5)
        >> Check(extra > 0).to(DISCOVER(IS_MONSTER, NON_TOKEN, COST == extra).summon())
    )


@gcard("19u:2", cost=5, rarity="DELTARUNE_RARE", soul_id=WZ27.MultiSoul("INTEGRITY", ("INTEGRITY", "JUSTICE")),
       text="INTEGRITY JUSTICE Deal 1 DMG to an enemy monster. Repeat this on the monsters adjacent to it that haven't been damaged by this effect yet, dealing 1 more damage each time.\nBullseye: Earn 1 G.")
class HarshRain(Spell):
    targets = ENEMY_MONSTERS
    l1, l2, l3 = Var(Card), Var(Card), Var(Card)
    r1, r2, r3 = Var(Card), Var(Card), Var(Card)
    # who is next to whom is worked out before anything dies
    magic = (
        SetVar(var=l1, value=LEFT(TARGET)) >> SetVar(var=l2, value=LEFT(l1)) >> SetVar(var=l3, value=LEFT(l2))
        >> SetVar(var=r1, value=RIGHT(TARGET)) >> SetVar(var=r2, value=RIGHT(r1)) >> SetVar(var=r3, value=RIGHT(r2))
        >> TARGET.hit(1) >> (l1 | r1).hit(2) >> (l2 | r2).hit(3) >> (l3 | r3).hit(4)
    )
    bullseye = YOU.earn_gold(1)


@gcard("19u:3", cost=25, rarity="DELTARUNE_RARE", soul_id=WZ27.MultiSoul("DETERMINATION", ("DETERMINATION", "BRAVERY")),
       text="DETERMINATION BRAVERY\nThis costs 1 less for each HP you are missing. Give every monster in your hand +1/+1, draw up to 3 cards and summon 2 random Lost Souls.")
class Overcome2(Spell):
    magic = (
        (HAND & IS_MONSTER).buff(attack=+1, hp=+1)
        >> DrawUpTo(3)
        >> DISCOVER(HAS_TRIBE(Tribe.LOST_SOUL), ~HAS_TRIBE(Tribe.ALL), n=2).summon()
    )

    def iter_modifiers(self, game):
        if self.zone is not CardZone.HAND:
            return
        me = game.player(self.controller_id)
        n = me.max_hp - me.hp
        yield IntModifier(
            kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="This costs 1 less for each HP you are missing",
            applies=lambda q: q.card is self, apply=lambda cost, q: cost - n,
        )


@gcard("19u:4", cost=1, rarity="DELTARUNE_RARE", statuses={LOOP: 1}, soul_id=WZ27.MultiSoul("PATIENCE", ("PATIENCE", "INTEGRITY")),
       text="PATIENCE INTEGRITY Loop (1). Draw up to 3 cards. Send the copy to the opponent's hand.")
class GiftForYou(Spell):
    magic = DrawUpTo(3) >> Check(COUNT(OPPONENT_HAND) < MAX_HAND_SIZE).to(
        LOOP_COPY.to_hand(controller=OPPONENT), else_=LOOP_COPY.erase()
    )


@gcard("19u:5", cost=5, rarity="DELTARUNE_RARE", soul_id=WZ27.MultiSoul("PERSEVERANCE", ("PERSEVERANCE", "JUSTICE")),
       text="PERSEVERANCE JUSTICE\nGive KR to every enemy monster with 3  ATK or less.\nKill every enemy monster with 3 HP or less.")
class DealDenied(Spell):
    magic = (ENEMY_MONSTERS & (ATTACK <= 3)).add_keyword(KR) >> (ENEMY_MONSTERS & (HP <= 3)).kill()


@gcard("19u:6", cost=2, rarity="UTY_RARE", soul_id=WZ27.MultiSoul("KINDNESS", ("KINDNESS", "DETERMINATION")),
       text="KINDNESS DETERMINATION\nKill an ally monster. Give it's remaining stats randomly split to monsters in your hand.")
class Selflessness(Spell):
    targets = ALLY_MONSTERS
    atk: Var[int] = Var(int, default=0)
    life: Var[int] = Var(int, default=0)
    _heir = (HAND & IS_MONSTER) >> RANDOM(1)
    magic = (
        SetVar(var=atk, value=TARGET.attack)
        >> SetVar(var=life, value=TARGET.hp)
        >> TARGET.kill()
        >> For(atk, _heir.buff(attack=+1))
        >> For(life, _heir.buff(hp=+1))
    )


# ----------------------------------------------------------------

@gcard("19v:0", cost=7, attack=4, hp=6, rarity="BASE_EPIC",
       text="Magic: Summon an exact copy of an ally non-DT monster.\nDelay: Kill the original one.")
class ResetBell(Monster):
    targets = ALLY_MONSTERS & NON_DT
    magic = (TARGET >> EXACT_COPY()).summon() >> SELF.schedule_delay_effect()
    delay = (TARGET & ALL_MONSTERS).kill()


@gcard("19w:0", cost=4, attack=3, hp=5, rarity="DELTARUNE_RARE",
       text="After you spend G on spells, draw a monster with +1/+1. Turbo: Add a {Fortune} to your hand.")
class PixelPippins(Monster):
    found: Var[Card] = Var(Card)
    turbo = GENERATE_CARD("Fortune").to_hand()

    @on_event(GoldSpentResult)
    def on_spent(self, res, game, **kwargs):
        if res.player_id != self.controller_id or res.reason != 'play_spell' or res.amount <= 0:
            return None
        return (
            SetVar(var=PixelPippins.found, value=(DECK & IS_MONSTER).first())
            >> YOU.draw(PixelPippins.found)
            >> (PixelPippins.found & HAND).buff(attack=+1, hp=+1)
        )


@gartifact("19y:1", rarity="TOKEN", text="Turn start: Give +1 ATK to a random ally monster.")
class CrabApple(Artifact):
    turn_start = (ALLY_MONSTERS >> RANDOM(1)).buff(attack=+1)


@gartifact("19y:2", rarity="TOKEN", text="Turn start: Give +1 HP to a random ally monster.")
class CloudyGlasses(Artifact):
    turn_start = (ALLY_MONSTERS >> RANDOM(1)).buff(hp=+1)


@gartifact("19y:3", rarity="TOKEN", text="Turn start: Heal 3 HP to a random damaged ally monster.")
class SeaTea(Artifact):
    turn_start = ((ALLY_MONSTERS & DAMAGED) >> RANDOM(1)).heal(3)


@gartifact("19y:4", rarity="TOKEN", text="Turn start: Deal 1 DMG to a random enemy monster.")
class WornNotebook(Artifact):
    turn_start = (ENEMY_MONSTERS >> RANDOM(1)).hit(1)


@enchantment("gallery-retirement-funds", name="Retirement Funds", image=_art("19y:5"),
             description=uc("After a monster is played here, Program (2): Switch: Equip [[_Crab Apple_]] or [[_Worn Notebook_]]. If it was a central slot, gain [[_Cloudy Glasses_]] or [[_Sea Tea_]] instead. This effect expires."))
class RetirementFunds(Enchantment):
    _equip = lambda name: YOU.add_artifact(ARTIFACT_BY_NAME(name))   # noqa: E731
    _gift = Check(SLOT_OF(SELF).pos == 0).to(_equip("Crab Apple"), else_=Check(SLOT_OF(SELF).pos == 1).to(
        _equip("Cloudy Glasses"), else_=Check(SLOT_OF(SELF).pos == 2).to(_equip("Sea Tea"), else_=_equip("Worn Notebook"))))

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if not res.is_played or res.monster.slot_id != self.slot_id:
            return None
        return Program(2).to(RetirementFunds._gift >> SELF.expire_enchantment())


@gartifact("19y:0", rarity="LEGENDARY", text="The first time you trigger a Program effect this game, gain 2 G. At the start of the game, enchant all ally slots with _Retirement Funds_.")
class OldMansStudy(Artifact):
    paid: StateVar[bool] = StateVar(default=False)
    game_start = ALLY_SLOTS.enchant(ENCHANTMENT_BY_NAME("Retirement Funds"))

    @on_event(WZ27.ProgramTriggered)
    def on_program(self, res, game, **kwargs):
        if res.player_id != self.controller_id or not self.active:
            return None
        return Check(OldMansStudy.paid == False).to(   # noqa: E712
            SetEntityState(state_var=OldMansStudy.paid, value=True) >> YOU.earn_gold(2)
        )


@gcard("1a3:0", cost=3, attack=3, hp=1, rarity="DELTARUNE_EPIC", keywords=HASTE,
       text="Haste. Bullseye: Add a copy of this to your hand with base +1/+1/+2 (keeps base stat changes).")
class Shell(Monster):
    next: Var[Card] = Var(Card)
    bullseye = (
        SetVar(var=next, value=_new("1a3:0"))
        >> next.set_base_stats(cost=SELF.base.cost + 1, attack=SELF.base.attack + 1, hp=SELF.base.hp + 2)
        >> next.to_hand()
    )


@gcard("1a3:1", cost=5, attack=2, hp=2, rarity="DELTARUNE_EPIC", keywords=ARMOR,
       text="Armor. Magic: Summon 2 {Falling Hammers} adjacent to this. They attack the monsters in front of them.")
class FallingHammer(Monster):
    one: Var[Card] = Var(Card)
    two: Var[Card] = Var(Card)
    magic = (
        SetVar(var=one, value=_new("1a3:1"))
        >> SetVar(var=two, value=_new("1a3:1"))
        >> one.summon(pos=SELF.pos - 1)
        >> two.summon(pos=SELF.pos + 1)
        >> Check(EXISTS(one & BOARD)).to(one.force_attack(FRONT(one)))
        >> Check(EXISTS(two & BOARD)).to(two.force_attack(FRONT(two)))
    )


@gcard("1a3:2", cost=8, attack=6, hp=3, rarity="DELTARUNE_EPIC",
       text="In your hand, this has -1 cost for each enemy monster on the board. Magic: Silence and attack the monster in front of this.")
class DetonationHammer(Monster):
    foe: Var[Card] = Var(Card)
    magic = SetVar(var=foe, value=FRONT(SELF)) >> Check(EXISTS(foe)).to(foe.silence() >> SELF.force_attack(foe))

    def iter_modifiers(self, game):
        if self.zone is not CardZone.HAND:
            return
        n = len(game.player(self.controller_id).opponent.board.cards)
        yield IntModifier(
            kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="In your hand, this has -1 cost for each enemy monster",
            applies=lambda q: q.card is self, apply=lambda cost, q: cost - n,
        )


@gcard("1a4:0", cost=4, attack=5, hp=6, rarity="DELTARUNE_RARE", keywords=TRANSPARENCY,
       text="Transparency Magic: Addeth a {Pixel Box} to your hand.")
class PixelRouxls(Monster):
    magic = _new("1a4:1").to_hand()


@gcard("1a4:1", cost=2, rarity="DELTARUNE_TOKEN",
       text="If this card is in your hand at the end of your turn, give a random ally monster -1/-1.")
class PixelBox(Spell):
    wz_from_hand = True

    @on_event(WZ27.TurnEnded)
    def on_turn_ended(self, res, game, **kwargs):
        if res.player_id != self.controller_id or self.zone is not CardZone.HAND:
            return None
        return (ALLY_MONSTERS >> RANDOM(1)).buff(attack=-1, hp=-1)


@gcard("1a7:0", cost=4, attack=4, hp=3, rarity="DELTARUNE_RARE",
       text="Dust: Silence all enemy monsters.")
class Scarfmark(Monster):
    dust = ENEMY_MONSTERS.silence()


@gcard("1ad:0", cost=5, attack=4, hp=4, rarity="DELTARUNE_RARE",
       text="Magic: Draw a card. If you have played another card costing 1+ G this turn, draw another.\nDust: Give all cards drawn by this -1 cost.")
class QuizVortex(Monster):
    first: StateVar[int] = StateVar(default=0)
    second: StateVar[int] = StateVar(default=0)
    top: Var[Card] = Var(Card)
    magic = (
        SetVar(var=top, value=DECK.first())
        >> YOU.draw_next()
        >> Check(EXISTS(top & HAND)).to(SetEntityState(state_var=first, value=top.id))
        >> Check(EXISTS(CARDS_PLAYED(scope=THIS_TURN) & (COST >= 1))).to(
            SetVar(var=top, value=DECK.first())
            >> YOU.draw_next()
            >> Check(EXISTS(top & HAND)).to(SetEntityState(state_var=second, value=top.id))
        )
    )
    dust = (
        Check(first != 0).to((RESOLVE_ENTITY(first) & HAND).buff(cost=-1))
        >> Check(second != 0).to((RESOLVE_ENTITY(second) & HAND).buff(cost=-1))
    )


@gcard("1ak:0", cost=3, attack=3, hp=1, rarity="BASE_EPIC", keywords=HASTE,
       text="Haste. Need: {Ice}, {Ice Cap} and {Snowman} in your dustpile. Magic: Erase them to add 3 {Ice Cap} to your hand.")
class IceCapTrio(Monster):
    _ice, _cap, _man = (DUSTPILE & (TEMPLATE_NAME == n) for n in ("Ice", "Ice Cap", "Snowman"))
    need = EXISTS(_ice) & EXISTS(_cap) & EXISTS(_man)
    magic = _ice.first().erase() >> _cap.first().erase() >> _man.first().erase() >> GENERATE_CARD("Ice Cap").to_hand() * 3


@gcard("1al:0", cost=2, attack=2, hp=2, rarity="BASE_RARE", keywords=TRANSPARENCY, tribes=[Tribe.TEMMIE],
       text="Transparency. Before this attacks, add a {Temmie 2} to your hand.")
class WallTemmie(Monster):
    @on_event(AttackDeclaredResult)
    def on_attack(self, res, game, **kwargs):
        return GENERATE_CARD("Temmie 2").to_hand() if res.attacker_id == self.id else None


@gcard("1am:0", cost=5, attack=3, hp=2, rarity="BASE_RARE", keywords=HASTE, tribes=[Tribe.TEMMIE],
       text="Haste. In your hand, this has -1 cost for each different Temmie you've played this game.")
class GalleryLongLegTem(Monster):

    def iter_modifiers(self, game):
        if self.zone is not CardZone.HAND:
            return
        n = len({r.card.template.id for r in game.log_by_type.get(CardPlayedResult, ()) if r.player_id == self.controller_id
                 and r.card.has_tribe(Tribe.TEMMIE)})
        yield IntModifier(
            kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="In your hand, this has -1 cost for each different Temmie you've played this game",
            applies=lambda q: q.card is self, apply=lambda cost, q: cost - n,
        )


@gcard("1an:0", cost=3, attack=3, hp=3, rarity="DELTARUNE_EPIC",
       text="Magic: Send an ally monster with a base cost of 2 or less G to your hand to gain Charge.")
class ChefSusie(Monster):
    targets = ALLY_MONSTERS & (BASE_COST <= 2)
    magic = TARGET.to_hand() >> SELF.add_keyword(CHARGE)


# "A Frog": the FROGGIT tribe, plus this post's own frogs (the gallery cards don't list a tribe).
_FROG = HAS_TRIBE(Tribe.FROGGIT) | (TEMPLATE_NAME == "Frog Spaceship") | (TEMPLATE_NAME == "Knight Frog") | (TEMPLATE_NAME == "Meca Froggit")
_POSITIVE = (HAS_KEYWORD(TAUNT) | HAS_KEYWORD(CHARGE) | HAS_KEYWORD(HASTE) | HAS_KEYWORD(ARMOR) | HAS_KEYWORD(CANDY)
             | HAS_KEYWORD(TRANSPARENCY) | HAS_KEYWORD(INVULNERABLE) | HAS_KEYWORD(DARKSPAWN) | HAS_STATUS(DODGE))


@gcard("1av:0", cost=4, attack=4, hp=4, rarity="UTY_EPIC", keywords=HASTE,
       text="Haste. Bullseye: Draw a Frog. Give it Haste.")
class FrogSpaceship(Monster):
    frog: Var[Card] = Var(Card)
    bullseye = SetVar(var=frog, value=(DECK & IS_MONSTER & _FROG).first()) >> YOU.draw(frog) >> (frog & HAND).add_keyword(HASTE)


@gcard("1av:1", cost=4, attack=5, hp=3, rarity="UTY_COMMON",
       text="Delay: If this has positive effects, gain Armor.")
class KnightFrog(Monster):
    magic = SELF.schedule_delay_effect()
    delay = Check(EXISTS(SELF & BOARD & _POSITIVE)).to(SELF.add_keyword(ARMOR))


@gcard("1av:2", cost=6, attack=5, hp=6, rarity="UTY_LEGENDARY", keywords=TAUNT,
       text="Taunt. Magic: Erase a Frog in your hand to copy it positive effects and stat buffs.")
class MecaFroggit(Monster):
    frog: Var[Card] = Var(Card)
    magic = YOU.choose(HAND & IS_MONSTER & _FROG).to(
        SetVar(var=frog, value=CHOICE_SELECTED)
        >> _copy_positive(frog)
        >> Check(frog.status(DODGE) > 0).to(SELF.set_status(DODGE, value=GREATEST(SELF.status(DODGE), frog.status(DODGE))))
        >> SELF.buff(attack=GREATEST(0, frog.buffs.attack), hp=GREATEST(0, frog.buffs.max_hp))
        >> frog.erase()
    )


@gcard("1az:0", cost=5, attack=3, hp=6, rarity="DELTARUNE_RARE", keywords=TAUNT,
       text="Taunt. Delay: if an ally monster died this turn, Catch a copy of it. Turn Start: If this has a caught monster, erase it to heal this equal to its cost.")
class CandleStand(Monster):
    wax: Var[Card] = Var(Card)
    magic = SELF.schedule_delay_effect()
    delay = Check(EXISTS(SELF & BOARD) & EXISTS(MONSTERS_DIED(scope=THIS_TURN, controller=YOU))).to(
        SELF.catch(MONSTERS_DIED(scope=THIS_TURN, controller=YOU).last() >> AS_TEMPLATES() >> GENERATE_CARD())
    )
    turn_start = SELF.release_caught_card(var=wax).to(SELF.heal(wax.cost))


@gcard("1ay:0", cost=6, attack=4, hp=3, rarity="DELTARUNE_EPIC", tribes=[Tribe.PLANT],
       text="Turn End: Erase 4 random Plants in your dustpile to summon a {Red Flower}.")
class AsgoreFlower(Monster):
    _plants = DUSTPILE & HAS_TRIBE(Tribe.PLANT)
    turn_end = Check(COUNT(_plants) >= 4).to((_plants >> RANDOM(4)).erase() >> GENERATE_CARD("Red Flower").summon())


@gcard("1aw:0", cost=1, attack=1, hp=1, rarity="UTY_COMMON", keywords=CHARGE, tribes=[Tribe.PLANT],
       text="Charge. Bullseye: Summon a {Green Clover}.")
class ShootingBud2(Monster):
    bullseye = GENERATE_CARD("Green Clover").summon()


@gcard("1ax:0", cost=2, attack=2, hp=2, rarity="BASE_LEGENDARY",
       text="Magic: Paralyze an enemy monster. Shock: Return this to your deck with +2/+1 and +1 base cost.")
class NoelleUndertale(Monster):
    targets = ENEMY_MONSTERS
    trips: StateVar[int] = StateVar(default=0)
    magic = TARGET.paralyze()
    shock = (
        SetEntityState(state_var=trips, value=trips + 1)
        >> SELF.to_deck()
        >> SELF.set_base_stats(cost=2 + trips)
        >> SELF.buff(attack=trips * 2, hp=trips)
    )


@gcard("1b9:0", cost=6, attack=4, hp=4, rarity="DELTARUNE_RARE", statuses={DODGE: 1},
       text="Dodge (1). Delay: If this has no Dodge, add a 2/2/2 {Ice Crystal} to your hand.")
class DancingSanta(Monster):
    ice: Var[Card] = Var(Card)
    magic = SELF.schedule_delay_effect()
    delay = Check(EXISTS(SELF & BOARD)).to(Check(SELF.status(DODGE) == 0).to(
        SetVar(var=ice, value=GENERATE_CARD("Ice Crystal"))
        >> ice.set_base_stats(cost=2, attack=2, hp=2)
        >> ice.to_hand()
    ))


@gcard("1b6:0", cost=2, attack=2, hp=2, rarity="DELTARUNE_COMMON", keywords=HASTE, statuses={LOOP: 1}, tribes=[Tribe.PLANT],
       text="Haste. Loop (1). Delay: If this is alive, give the copy +1 Loop.")
class Lillypad(Monster):
    magic = SELF.schedule_delay_effect()
    delay = Check(EXISTS(SELF & BOARD) & EXISTS(LOOP_COPY & HAND)).to(
        LOOP_COPY.set_status(LOOP, value=LOOP_COPY.status(LOOP) + 1)
    )


@gcard("1bb:0", cost=7, attack=4, hp=8, rarity="DELTARUNE_EPIC",
       text="Ally Program effects costing 5 or less deal DMG to this instead of spending G.")
class FunnyEgg(Monster):
    wz_pays_program = 5


@gcard("1bc:0", cost=4, attack=3, hp=2, rarity="DELTARUNE_EPIC", keywords=TRANSPARENCY,
       text="Transparency. After this loses Transparency: Summon {Dancing Kikky}.")
class ShortMike(Monster):
    hidden: StateVar[bool] = StateVar(default=True)
    _reveal = Check((hidden == True) & EXISTS(SELF & BOARD & ~HAS_KEYWORD(TRANSPARENCY))).to(   # noqa: E712
        SetEntityState(state_var=hidden, value=False) >> _new("1bc:1").summon()
    )
    turn_start = _reveal

    @on_event(AttackResolvedResult)
    def on_attack(self, res, game, **kwargs):
        return ShortMike._reveal if res.attacker_id == self.id else None

    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        return ShortMike._reveal if res.target_id == self.id and not res.killed else None


@gcard("1bc:1", cost=3, attack=2, hp=2, rarity="DELTARUNE_TOKEN", statuses={DODGE: 1},
       text="Dodge (1). Support: Give the attacker +1 Dodge and lose this Support. Program (1): Regain this support and lose this Program.")
class DancingKikky(Monster):
    program = NO_EFFECT   # (the Program icon)
    spare: StateVar[bool] = StateVar(default=True)
    support = (
        ATTACKER.set_status(DODGE, value=ATTACKER.status(DODGE) + 1)
        >> SELF.toggle_ability(SUPPORT, False)
        >> Check(spare == True).to(Program(1).to(   # noqa: E712
            SELF.toggle_ability(SUPPORT, True) >> SetEntityState(state_var=spare, value=False)
        ))
    )


@gcard("1bd:0", cost=6, attack=2, hp=3, rarity="DELTARUNE_RARE", keywords=HASTE,
       text="Haste. In your hand, this has -1 cost for each ally monster. Magic: Gain +1 ATK for each enemy monster.")
class WaitressLion(Monster):
    magic = SELF.buff(attack=COUNT(ENEMY_MONSTERS))

    def iter_modifiers(self, game):
        if self.zone is not CardZone.HAND:
            return
        n = len(game.player(self.controller_id).board.cards)
        yield IntModifier(
            kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="In your hand, this has -1 cost for each ally monster",
            applies=lambda q: q.card is self, apply=lambda cost, q: cost - n,
        )


@gcard("1be:0", cost=5, attack=2, hp=6, rarity="DELTARUNE_RARE",
       text="After an ally Program is triggered, deal DMG equal to its cost randomly split among all enemy monsters and Silence this.")
class BandSweet(Monster):
    @on_event(WZ27.ProgramTriggered)
    def on_program(self, res, game, **kwargs):
        if res.player_id != self.controller_id or self.zone is not CardZone.BOARD:
            return None
        return For(res.amount, (ENEMY_MONSTERS >> RANDOM(1)).hit(1)) >> SELF.silence()


@gcard("1bf:0", cost=3, attack=3, hp=3, rarity="DELTARUNE_RARE", keywords=TAUNT,
       text="Taunt. After an ally Program is triggered, heal HP equal to its cost. If this has full HP, gain base HP instead.")
class BandKK(Monster):
    @on_event(WZ27.ProgramTriggered)
    def on_program(self, res, game, **kwargs):
        if res.player_id != self.controller_id or self.zone is not CardZone.BOARD:
            return None
        return Check(EXISTS(SELF & DAMAGED)).to(SELF.heal(res.amount), else_=SELF.set_base_stats(hp=SELF.base.hp + res.amount))


@gcard("1bh:0", cost=3, attack=2, hp=2, rarity="DELTARUNE_COMMON", keywords=ARMOR,
       text="Armor. Magic: Switch: Summon a [[{Left Tentacle}]] or a [[{Right Tentacle}]].\nDust: Kill it.")
class TakoyakiStand2(Monster):
    arm: Var[Card] = Var(Card)
    held: StateVar[int] = StateVar(default=0)
    magic = (
        Switch(left=SetVar(var=arm, value=GENERATE_CARD("Left Tentacle")), right=SetVar(var=arm, value=GENERATE_CARD("Right Tentacle")))
        >> arm.summon().to(SetEntityState(state_var=held, value=arm.id))
    )
    dust = Check(held != 0).to((RESOLVE_ENTITY(held) & ALL_MONSTERS).kill())


# ================================================================== batch 5 (2026-12-30)
@gcard("1bk:0", cost=2, attack=3, hp=2, rarity="DELTARUNE_RARE",
       text="Turn end: Erase a {Hyperlink Blocked} in the opponent's deck to draw a card with -1 cost.")
class Telephone(Monster):
    top: Var[Card] = Var(Card)
    _link = OPPONENT_DECK & (TEMPLATE_NAME == "Hyperlink Blocked")
    turn_end = Check(EXISTS(_link)).to(
        _link.first().erase()
        >> SetVar(var=top, value=DECK.first())
        >> YOU.draw_next()
        >> (top & HAND).buff(cost=-1)
    )


@gcard("1bo:0", cost=4, attack=4, hp=5, rarity="BASE_COMMON", statuses={LOOP: 1},
       text="Loop (1). Magic: Erase an Amalgamate from your hand to copy it buffs.")
class FreakHeads(Monster):
    magic = YOU.choose(HAND & IS_MONSTER & HAS_TRIBE(Tribe.AMALGAMATE)).to(
        SELF.buff(attack=GREATEST(0, CHOICE_SELECTED.buffs.attack), hp=GREATEST(0, CHOICE_SELECTED.buffs.max_hp))
        >> CHOICE_SELECTED.erase()
    )


@gcard("1bu:0", cost=6, attack=6, hp=6, rarity="BASE_RARE",
       text="Need: you _Erased_ a card from your hand this turn. Magic: Erase target monster with 4 HP or less.")
class Chainsaw(Monster):
    need = EXISTS(HAND_ERASED(scope=THIS_TURN))
    targets = ALL_MONSTERS & (HP <= 4)
    magic = TARGET.erase()


@gcard("1bv:0", cost=5, attack=5, hp=6, rarity="UTY_COMMON",
       text="This has +1/+1 and Haste if you have 7 cards in hand.")
class Goosic(Monster):
    wz_lends = ((ID == SELF.id) & (COUNT(HAND) == 7), HASTE)

    def iter_modifiers(self, game):
        if self.zone is not CardZone.BOARD:
            return
        if len(game.player(self.controller_id).hand.cards) != 7:
            return
        yield IntModifier(
            kind=ModKind.ATTACK, layer=StatLayer.ADD, source=self, description="+1 ATK while you have 7 cards in hand",
            applies=lambda q: q.monster is self, apply=lambda attack, q: attack + 1,
        )
        yield IntModifier(
            kind=ModKind.MAX_HP, layer=StatLayer.ADD, source=self, description="+1 HP while you have 7 cards in hand",
            applies=lambda q: q.monster is self, apply=lambda max_hp, q: max_hp + 1,
        )


@gcard("1by:0", cost=6, attack=5, hp=3, rarity="DELTARUNE_EPIC", statuses={DODGE: 1},
       text="Dodge (1). After this loses a Dodge and Magic: Enchant an empty and unenchanted enemy slot with _The Flame_.")
class ServerKris(Monster):
    magic = ((ENEMY_SLOTS & EMPTY_SLOT & UNENCHANTED_SLOT) >> RANDOM(1)).enchant(ENCHANTMENT_BY_NAME("The Flame"))

    @on_event(DodgeConsumedResult)
    def on_dodge(self, res, game, **kwargs):
        if res.monster_id != self.id or self.zone is not CardZone.BOARD:
            return None
        return ((ENEMY_SLOTS & EMPTY_SLOT & UNENCHANTED_SLOT) >> RANDOM(1)).enchant(ENCHANTMENT_BY_NAME("The Flame"))


@gcard("1bz:0", cost=5, attack=4, hp=4, rarity="DELTARUNE_EPIC",
       text="Magic: Erase a card in your hand, enchant a random unenchanted enemy slot with _The Flame_ for every 2 G it cost.")
class ChefSusie2(Monster):
    worth: Var[int] = Var(int, default=0)
    magic = YOU.choose(HAND).to(
        SetVar(var=worth, value=CHOICE_SELECTED.cost // 2)
        >> CHOICE_SELECTED.erase()
        >> For(LEAST(4, worth), ((ENEMY_SLOTS & UNENCHANTED_SLOT) >> RANDOM(1)).enchant(ENCHANTMENT_BY_NAME("The Flame")))
    )


@gcard("1c0:0", cost=7, attack=3, hp=8, rarity="DELTARUNE_EPIC",
       text="Magic: Add a {Food Stack} to your hand. Support: If the attacker has HP buffs, give it +1 Loop.")
class ChefRalsei2(Monster):
    stack: Var[Card] = Var(Card)
    magic = GENERATE_CARD("Food Stack").to_hand()
    # "it" = the Food Stack this card made, while it's in your hand (not the attacker)
    support = Check(ATTACKER.buffs.max_hp > 0).to(
        ForEach(HAND & (TEMPLATE_NAME == "Food Stack") & (CREATOR_ID == SELF.id), var=stack, effect=stack.set_status(LOOP, value=stack.status(LOOP) + 1))
    )


@gcard("1c1:0", cost=6, attack=4, hp=6, rarity="DELTARUNE_EPIC",
       text="Need: Your hand has 2 non-Generated duplicates. Magic: Enchant an enemy slot with _Purple Tile_.")
class PixelRouxls2(Monster):
    _own = HAND & NON_GENERATED
    need = COUNT(_own) > COUNT_DISTINCT(_own, TEMPLATE_ID)
    targets = ENEMY_SLOTS
    magic = TARGET.enchant(ENCHANTMENT_BY_NAME("Purple Tile"))


@gcard("1c2:0", cost=2, attack=1, hp=1, rarity="UTY_RARE", keywords=TRANSPARENCY, statuses={DODGE: 1},
       text="Transparency. Dodge (1).")
class MicroFroggit(Monster):
    pass


@gcard("1c3:0", cost=4, attack=3, hp=4, rarity="UTY_EPIC", statuses={MOLD_SPORE: 1},
       text="_Mold Spore_ (1). Magic: Give all other monsters +1 _Mold Spore_. After a Mold is summoned, gain +1/+1.")
class WhitePlants(Monster):
    each: Var[Card] = Var(Card)
    magic = ForEach(ALL_MONSTERS & ~SELF, var=each, effect=each.set_status(MOLD_SPORE, value=each.status(MOLD_SPORE) + 1))

    @on_event(MonsterSummonedResult)
    def on_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.monster_id == self.id or not res.monster.has_tribe(Tribe.MOLD):
            return None
        return SELF.buff(attack=+1, hp=+1)


@gcard("1c4:0", cost=5, attack=3, hp=5, rarity="UTY_RARE",
       text="Magic: Remove all positive effects from all other monsters.")
class Flier2(Monster):
    magic = WZ28.RemovePositive(target=ALL_MONSTERS & ~SELF)


@gcard("1c7:0", cost=4, attack=4, hp=3, rarity="DELTARUNE_EPIC", tribes=[Tribe.ALL],
       text="Synergy: Add a copy of the last non-DT monster with a Tribe you played this turn to your hand.")
class ScuffedMachine(Monster):
    synergy = (
        (CARDS_PLAYED(scope=THIS_TURN) & IS_MONSTER & HAS_ANY_TRIBE & NON_DT & (CARD_ID != SELF.id)).last()
        >> AS_TEMPLATES() >> GENERATE_CARD()
    ).to_hand()


@gcard("1cb:0", cost=3, attack=3, hp=3, rarity="UTY_COMMON", statuses={LOOP: 1},
       text="Loop (1). Magic and Support: Turn a random card in your hand Generated by this into a random card with -1 cost.")
class TellyVis(Monster):
    old: Var[Card] = Var(Card)
    new: Var[Card] = Var(Card)
    _zap = SetVar(var=old, value=(HAND & GENERATED_BY(SELF)) >> RANDOM(1)) >> Check(EXISTS(old)).to(
        SetVar(var=new, value=DISCOVER(NON_TOKEN))
        >> old.turn_into(new)
        >> new.buff(cost=-1)
    )
    magic = _zap
    support = _zap


# ---------------------------------------------------------------- 1cc AFTERLIFE Flowey and the Specimens
_AFTERLIFE = ARTIFACTS["1cc:0"][1]
# the Specimens and the first keyword on each
_SPECIMENS = {"1cc:2": HASTE, "1cc:3": DODGE, "1cc:4": CANDY, "1cc:5": ARMOR, "1cc:6": TAUNT, "1cc:7": DARKSPAWN}
_SPECIMEN_OF = {_id(k): k for k in _SPECIMENS}


def _afterlife(ctx):
    return next((a for a in _me(ctx).artifacts if a.name == _AFTERLIFE), None)


def _theme(ctx, card):
    """Plays that card's theme now (Wizascript 1.10.1; themes/index.json: "told")."""
    game = ctx.game
    if getattr(game, 'wz_jingles', None) is None:
        try:
            game.wz_jingles = []
        except AttributeError:
            return
    game.wz_jingles.append(card.template.name.replace(Z, ''))


def _met(art, key):
    """This Specimen has been summoned (or turned into) this game: the artifact remembers it."""
    art.state['wz:met'] = tuple(sorted({*art.state.get('wz:met', ()), key}))


def _afterlife_gifts(ctx, monster):
    """The first keyword of each different Specimen in your dustpile."""
    there = {c.template_id for c in _me(ctx).dustpile.cards}
    m = RESOLVE_ENTITY(monster.id)
    for key, k in _SPECIMENS.items():
        if _id(key) in there:
            yield m.set_status(DODGE, value=GREATEST(1, m.status(DODGE))) if k is DODGE else m.add_keyword(k)


@gartifact("1cc:0", rarity="TOKEN",
           text="After you summon an {AFTERLIFE Flowey} or _Specimen_ Generated by {AFTERLIFE Flowey}, give it the first keyword of each unique _Specimen_ in your dustpile and trigger their Magic.")
class Afterlife(Artifact):
    # (a Flowey you play does this itself, once it has turned into its Specimen)
    @on_event(MonsterSummonedResult)
    def on_summoned(self, res, game, **kwargs):
        if res.player_id != self.controller_id:
            return None
        key = _SPECIMEN_OF.get(res.monster.template.id)
        flowey = res.monster.template.id == _id("1cc:1")
        if key is None and not (flowey and self.active and not res.is_played):
            return None

        def run(ctx):
            art, m = ctx.source, ctx.game.entity(res.monster_id)
            if key is not None:
                _met(art, key)
                maker = ctx.game.entity(m.creator_id) if m.creator_id is not None else None
                if not art.active or getattr(maker, 'template_id', None) != _id("1cc:1"):
                    return
                yield from _afterlife_gifts(ctx, m)
            if not res.is_played and m.zone is CardZone.BOARD:
                yield RESOLVE_ENTITY(m.id).trigger_ability(MAGIC)

        return _script(run)


@gcard("1cc:1", cost=9, attack=9, hp=9, rarity="UTY_DETERMINATION", statuses={LOOP: 6},
       text="Loop (6). Magic: Enter the _AFTERLIFE_. Look at all _Specimens_ you haven't summoned this game and choose one to turn into.")
class AfterlifeFlowey(Monster):
    new: Var[Card] = Var(Card)

    def _magic(ctx):
        yield YOU.add_artifact(ARTIFACT_BY_NAME(_AFTERLIFE))
        art, me = _afterlife(ctx), ctx.source
        if art is None or me.zone is not CardZone.BOARD:
            return
        left = [k for k in _SPECIMENS if k not in art.state.get('wz:met', ())]
        now = me
        if left:
            options = CARD_BY_NAME(_name(left[0]))
            for k in left[1:]:
                options = options | CARD_BY_NAME(_name(k))
            yield YOU.choose(options >> GENERATE_CARD()).to(
                SetVar(var=AfterlifeFlowey.new, value=CHOICE_SELECTED) >> SELF.turn_into(AfterlifeFlowey.new)
            )
            now = ctx.vars['_choice_selected'][0]
            _met(art, _SPECIMEN_OF[now.template_id])
        _theme(ctx, now)
        if art.active and now.zone is CardZone.BOARD:
            yield from _afterlife_gifts(ctx, now)
            if now is not me:
                yield RESOLVE_ENTITY(now.id).trigger_ability(MAGIC)

    magic = _script(_magic)


@gcard("1cc:2", cost=9, attack=3, hp=3, rarity="UTY_TOKEN", keywords=HASTE,
       text="Haste. Dust: Summon a copy of this with -1/-1 base stats.")
class ClaySpecimen(Monster):
    dust = Check(SELF.base.hp > 1).to(_new("1cc:2").summon(attack=GREATEST(0, SELF.base.attack - 1), hp=SELF.base.hp - 1))


@gcard("1cc:3", cost=9, attack=4, hp=4, rarity="UTY_TOKEN", statuses={DODGE: 1},
       text="Dodge (1). Support: Steal 1/1 from the target enemy monster.")
class PaperSpecimen(Monster):
    support = Check(EXISTS(DEFENDER & ENEMY_MONSTERS)).to(
        Check(DEFENDER.attack >= 1).to(SELF.buff(attack=+1) >> DEFENDER.buff(attack=-1))
        >> SELF.buff(hp=+1) >> DEFENDER.buff(hp=-1)
    )


@gcard("1cc:4", cost=9, attack=5, hp=5, rarity="UTY_TOKEN", keywords=CANDY,
       text="Candy. Turn end: Heal 3 HP to all other ally monsters. Excess healing goes to you.")
class PatchworkSpecimen(Monster):
    each: Var[Card] = Var(Card)
    extra: Var[int] = Var(int, default=0)
    turn_end = (
        SetVar(var=extra, value=0)
        >> ForEach(ALLY_MONSTERS & ~SELF, var=each, effect=(
            SetVar(var=extra, value=extra + GREATEST(0, 3 - each.hp_missing)) >> each.heal(3)
        ))
        >> Check(extra > 0).to(YOU.heal(extra))
    )


@gcard("1cc:5", cost=9, attack=6, hp=6, rarity="UTY_TOKEN", keywords=ARMOR,
       text="Armor. Turn start: Give all cards in your hand -1/+1/+1.")
class MechanicSpecimen(Monster):
    turn_start = HAND.buff(cost=-1) >> (HAND & IS_MONSTER).buff(attack=+1, hp=+1)


@gcard("1cc:6", cost=9, attack=7, hp=7, rarity="UTY_TOKEN", keywords=TAUNT,
       text="Taunt. Shock: Deal 2 DMG to all enemies.")
class OrganicSpecimen(Monster):
    shock = ENEMIES.hit(2)


@gcard("1cc:7", cost=9, attack=8, hp=8, rarity="UTY_TOKEN", keywords=DARKSPAWN,
       text="Darkspawn. Magic: Attack all enemy monsters.")
class PolygonalSpecimen(Monster):
    each: Var[Card] = Var(Card)
    magic = _attack_all(ENEMY_MONSTERS, each)


# ----------------------------------------------------------------
@gcard("1cd:0", cost=5, attack=3, hp=5, rarity="DELTARUNE_RARE", statuses={DODGE: 1},
       text="Dodge (1). Magic: Enchant a random unenchanted ally and enemy slot with _Soil_.")
class ZenLooker(Monster):
    magic = (
        ((ALLY_SLOTS & UNENCHANTED_SLOT) >> RANDOM(1)).enchant(ENCHANTMENT_BY_NAME("Soil"))
        >> ((ENEMY_SLOTS & UNENCHANTED_SLOT) >> RANDOM(1)).enchant(ENCHANTMENT_BY_NAME("Soil"))
    )


@gcard("1ce:0", cost=4, attack=3, hp=7, rarity="DELTARUNE_COMMON", keywords=TAUNT,
       text="Taunt. This can't attack while you have 1+ G.")
class DancingSanta2(Monster):
    wz_lends = ((ID == SELF.id) & (YOU.gold >= 1), DISARMED)


@gcard("1cf:0", cost=11, attack=6, hp=5, rarity="DELTARUNE_LEGENDARY", keywords=DARKSPAWN,
       text="Darkspawn. Magic: Cast a copy of each unique non-TOKEN spell you've played this game with 10 or less base cost on random targets.")
class SoundOfJustice2(Monster):
    spells: Var[TargetSelector] = Var(TargetSelector)
    each: Var[Card] = Var(Card)
    magic = (
        SetVar(var=spells, value=(CARDS_PLAYED() & IS_SPELL & NON_TOKEN & (BASE_COST <= 10)) >> AS_TEMPLATES() >> DISTINCT(ID) >> GENERATE_CARD())
        >> ForEach(spells, var=each, effect=Cast(card=each, controller=YOU))
    )


@gcard("1cg:0", cost=5, attack=4, hp=4, rarity="DELTARUNE_RARE", keywords=TAUNT | HASTE,
       text="Taunt. Haste. Magic: Summon an enemy {Poppup} and trigger its Magic.")
class Poppup(Monster):
    pop: Var[Card] = Var(Card)
    magic = SetVar(var=pop, value=_new("1cg:0", controller=OPPONENT)) >> pop.summon(controller=OPPONENT).to(pop.trigger_ability(MAGIC))


@gcard("1ch:0", cost=6, attack=5, hp=5, rarity="DELTARUNE_EPIC", keywords=HASTE, tribes=[Tribe.PLUG],
       text="Haste. After this attacks and kills a monster, add a {Control Wire} to your hand.")
class PluggedBerdly(Monster):
    @on_event(AttackResolvedResult)
    def on_attack(self, res, game, **kwargs):
        if res.attacker_id != self.id or not res.defender_dead or not isinstance(game.entity(res.defender_id), Monster):
            return None
        return GENERATE_CARD("Control Wire").to_hand()


@gcard("1ci:0", cost=3, attack=2, hp=2, rarity="BASE_RARE", tribes=[Tribe.PLANT],
       text="Turbo: Add 2 {Stars} to your dustpile. \nMagic: Summon up to 3 {Stars} from your dustpile.")
class WaterfallFlower(Monster):
    fallen: Var[TargetSelector] = Var(TargetSelector)
    back: Var[TargetSelector] = Var(TargetSelector)
    turbo = WZ28.ToDustpile(target=GENERATE_CARD("Star"), controller=YOU) * 2
    magic = (
        SetVar(var=fallen, value=(DUSTPILE & (TEMPLATE_NAME == "Star")) >> RANDOM(LEAST(3, EMPTY_SLOTS(BOARD))))
        >> SetVar(var=back, value=fallen >> COPY())
        >> fallen.erase()
        >> back.summon()
    )


# ================================================================== batch 6 (2026-12-31)
# "Cards that heal": their own effect heals a monster or a player. Left out: TOKEN and DT cards, White Mage itself, and cards that
# only need or change healing (Green, Miss Mizzle, Bubble Lad). A new card that heals has to be added here by hand.
_HEALS = [
    "Vegetoid", "Knight Knight", "Shyren", "Mad Dummy", "Asriel", "Asriel Dreemurr", "Heal", "Water Cooler", "Pie", "Big Mouth",
    "MTT Fountain", "Last Dream", "Dancer Mettaton", "Tree", "Soul Drain", "Clover Hydra", "Nurse Mouth", "Ponman", "Worm",
    "Clover Head", "Goner Clam", "Shyren's Agent", "Campfire", "Rudolph", "Water Sausage", "Fireplace", "Long Sink", "Baking Queen",
    "Totemic Guard", "Spaghetti", "Dog Cone", "Ruins Tree", "Watching Man", "Drinki", "Food Enjoyer", "Oasis", "Pancakes", "Wicabel",
    "Mizzle", "Rockstar Susie",
] + [_name(k) for k in ("13a:0", "13c:0", "13y:0", "14k:0", "11l:1", "14c:0", "18d:0", "194:2", "19d:0", "19u:1", "1az:0", "1bf:0")]


def _any_of(preds):
    """One of these, as a shallow tree (blocks allow 48 levels)."""
    while len(preds) > 1:
        preds = [preds[i] | preds[i + 1] if i + 1 < len(preds) else preds[i] for i in range(0, len(preds), 2)]
    return preds[0]


@gcard("1bq:0", cost=2, attack=2, hp=3, rarity="BASE_COMMON",
       text="Magic: If you played this on an enchanted slot, gain +2/+1.")
class GolfFlag(Monster):
    magic = Check(EXISTS(SLOT_OF(SELF) & ENCHANTED_SLOT)).to(SELF.buff(attack=+2, hp=+1))


@gcard("1br:0", cost=7, attack=6, hp=8, rarity="BASE_LEGENDARY",
       text="Need: You healed an ally this turn. Magic: Look at 4 other random non-DT cards that heal. Choose one to add to your hand with -3 cost.")
class WhiteMage(Monster):
    need = EXISTS(HEALING_DONE(controller=YOU, scope=THIS_TURN))
    magic = YOU.choose(DISCOVER(NON_TOKEN, NON_DT, _any_of([TEMPLATE_NAME == n for n in dict.fromkeys(_HEALS)]), n=4)).to(
        CHOICE_SELECTED.buff(cost=-3) >> CHOICE_SELECTED.to_hand()
    )


@gcard("1bs:0", cost=8, attack=7, hp=8, rarity="BASE_COMMON", tribes=[Tribe.ROYAL_GUARD],
       text="Magic: Look at all Dust Royal Guards in your dustpile and choose one. Erase it to trigger its Dust.")
class SamuraiGuard(Monster):
    magic = YOU.choose(DUSTPILE & IS_MONSTER & HAS_TRIBE(Tribe.ROYAL_GUARD) & HAS_ABILITY(DUST)).to(
        CHOICE_SELECTED.erase() >> CHOICE_SELECTED.trigger_ability(DUST)
    )


@gcard("1bt:0", cost=3, attack=3, hp=3, rarity="BASE_COMMON", tribes=[Tribe.ROYAL_GUARD],
       text="Magic and Dust: Give a random Royal Guard in your hand -1 cost.")
class SportingGuard(Monster):
    magic = dust = ((HAND & HAS_TRIBE(Tribe.ROYAL_GUARD)) >> RANDOM(1)).buff(cost=-1)


@gcard("1bw:0", cost=5, attack=4, hp=4, rarity="BASE_COMMON",
       text="Magic: Swap the ATK and HP of adjacent ally monsters. Delay: Give them +1/+1.")
class MadjickHead(Monster):
    swapped: Var[TargetSelector] = Var(TargetSelector)
    magic = SetVar(var=swapped, value=ADJACENT(SELF)) >> swapped.swap_stats() >> SELF.schedule_delay_effect()
    delay = (swapped & ALLY_MONSTERS).buff(attack=+1, hp=+1)


# ================================================================== engine hooks (run once per session)
import deltacards.engine.timing_windows as _tw

# "In your hand" effects (none in the pool right now). The engine only sends events to cards on the board (and
# enchantments, souls, artifacts), so cards listed here also hear them from their owner's hand.
_HAND_LISTENERS = set()
from deltacards.engine.game import Game as _Game
if not getattr(_Game._iter_event_sources_of_player, '_wz_hand', False):
    _wz_orig_sources = _Game._iter_event_sources_of_player

    def _wz_sources(self, player, board_only=False):
        yield from _wz_orig_sources(self, player, board_only)
        if not board_only:
            for c in list(player.hand.cards):
                if c.template_id in _HAND_LISTENERS:
                    yield c

    _wz_sources._wz_hand = True
    _Game._iter_event_sources_of_player = _wz_sources

# The SOUL: a switched-off soul is left out wherever the engine asks who has an effect (abilities, reactions and
# "would die", modifiers, and the turn start / end windows).
from deltacards.engine.modifiers import RulesEngine as _Modifiers
if not getattr(_Game, '_wz_soul_off', False):
    _Game._wz_soul_off = True
    _wz_sources_with_soul = _Game._iter_event_sources_of_player
    _wz_modifier_sources = _Modifiers.iter_modifier_sources
    _wz_valid_source = _tw._resolve_valid_source

    def _wz_sources_soul(self, player, board_only=False):
        for e in _wz_sources_with_soul(self, player, board_only):
            if e is player.soul and _soul_is_off(player):
                continue
            yield e

    def _wz_modifiers_soul(self):
        off = {id(p.soul) for p in self.game.players.values() if _soul_is_off(p)}
        for e in _wz_modifier_sources(self):
            if id(e) not in off:
                yield e

    def _wz_valid_soul(entry, ctx, player):
        if entry.bucket == 'soul' and _soul_is_off(player):
            return None
        return _wz_valid_source(entry, ctx, player)

    _Game._iter_event_sources_of_player = _wz_sources_soul
    _Modifiers.iter_modifier_sources = _wz_modifiers_soul
    _tw._resolve_valid_source = _wz_valid_soul
