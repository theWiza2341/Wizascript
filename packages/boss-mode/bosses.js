// packages/boss-mode/bosses.js
//
// The bosses shown on the Boss Mode tab, in the order of UC's old monthly Boss Mode (Seasons 42-47,
// January-June 2020). Each one's rules live in its Deltacards content file (py/<id>.py); this list is
// only what the tab shows before a match (no engine loaded there). Add a future boss here + its .py file
// (+ WZ_BOSSES in py/match.py + BOSS_LOOK in runtime.js).
export const BOSSES = [
  {
    id: "sans",
    name: "Sans",
    soul: "SANS",
    avatar: "Ketchup_Sans",
    hp: 1,
    // Copied from the boss file's soul (soul-sans-desc); 280-boss-mode-test checks they still match.
    passive: "Immune to {{KW:FATIGUE}}. {{KW:INVULNERABLE}} during your turn and while there are ally monsters in play.<br>Start with 10 {{ARTIFACT:6000101}} counters. Before you would take {{DMG}} or lose {{HP}}, spend one to negate it and end the opponent's turn.<br>{{KW:TURN_START}}: If you spent a counter during the opponent's last turn, summon monsters/spells and trigger their {{KW:MAGIC}} effects. If you can't, add a {{CARD:351|1}} to your hand instead.<br>Bad Time Exclusive - {{KW:TURN_END}}: Deal 1 {{DMG}} to the opponent for each card in your hand.",
  },
  {
    id: "toriel",
    name: "Toriel",
    soul: "TORIEL",
    avatar: "Young_Toriel",
    hp: 30,
    // Copied from the boss file's soul (soul-toriel-desc); 280-boss-mode-test checks they still match.
    passive: "Immune to {{KW:FATIGUE}}. {{KW:TURN_START}}: Draw an extra card if your hand isn't full.<br>{{KW:TURN_END}}: Give 1 {{KW:BOSS_BURN}} to all enemy monsters.<br>Bad Time Exclusive - Start with +30 {{HP}}. Give 2 {{KW:BOSS_BURN}} instead.",
  },
  {
    id: "asgore",
    name: "Asgore",
    soul: "ASGORE",
    avatar: "Souls_Collection",
    hp: 60,
    // Copied from the boss file's soul (soul-asgore-desc); 280-boss-mode-test checks they still match.
    passive: "Immune to {{KW:FATIGUE}}. {{KW:TURN_START}}: Draw an extra card if your hand isn't full and kill a random damaged enemy monster.<br>While you have less than half of your max {{HP}}, ally monsters have {{STATS:+1|+1}}.<br>Bad Time Exclusive - Start with +40 {{HP}}. Ally monsters have {{STATS:+2|+2}} instead.",
  },
  {
    id: "jevil",
    name: "Jevil",
    soul: "JEVIL",
    avatar: "Little_Devil",
    hp: 42,
    // Copied from the boss file's soul (soul-jevil-desc); 280-boss-mode-test checks they still match.
    passive: "Immune to {{KW:FATIGUE}}. The World's Revolving!<br>{{KW:TURN_END}}: Cast a random {{TRIBE:CHAOS_WEAPON|1}}.<br>Bad Time Exclusive - Start with +27 {{HP}}. {{KW:TURN_END}}: Also cast a second, different {{TRIBE:CHAOS_WEAPON|1}}.",
  },
  {
    id: "omega",
    name: "Omega Flowey",
    soul: "OMEGA_FLOWEY",
    avatar: "Flower_God",
    hp: 30,
    // Copied from the boss file's soul (soul-omega-flowey-desc); 280-boss-mode-test checks they still match.
    passive: "Immune to {{KW:FATIGUE}}. Can {{CARD:6500001|1}} and {{CARD:6500002|1}} at will. HAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHA<br>Bad Time Exclusive - Start with +30 {{HP}}. Your attacks are relentless.",
  },
  {
    id: "muffet",
    name: "Muffet",
    soul: "MUFFET",
    avatar: "Golden_Muffet",
    hp: 40,
    // Copied from the boss file's soul (soul-muffet-desc); 280-boss-mode-test checks they still match.
    passive: "Immune to {{KW:FATIGUE}}. Ally {{TRIBE:ARACHNID|2}} have {{STATS:+1|+1}} for each other {{TRIBE:ARACHNID|1}} on the board. {{KW:TURN_START}}: Add a {{CARD:115|1}} to both decks.<br>Bad Time Exclusive - Start with +20 {{HP}}. Ally {{TRIBE:ARACHNID|2}} have {{STATS:+2|+2}} instead.",
  }
];

// Names the passives refer to that UC's own translations don't have (boss-only keywords, artifacts and
// cards), so the tab can render the passive with UC's markup before the engine exists.
export const BOSS_TEXT = {
  "kw-boss-burn": "Burn",
  "kw-boss-burn-desc": "{{KW:TURN_START}}: Deal (x) {{DMG}} to this monster's owner.",
  "kw-balance": "Balance",
  "kw-balance-desc": "{{KW:TURN_END}}: If this has 3+ counters and is in your hand, give it -1 {{COST}}. Otherwise, gain a counter.",
  "artifact-name-6000101": "Quick Step",
  "artifact-6000101": "Start with 10 counters. Before you are about to take {{DMG}} or lose {{HP}}, spend a counter to negate it and end the opponent's turn.",
  "card-name-6500001": "Save",
  "card-6500001": "Save the board.",
  "card-name-6500002": "Load",
  "card-6500002": "Load the saved board.",
};

// Bosses not on the regular list. Wiza (the Card Gallery's boss) shows at the bottom of the tab once it's
// been unlocked from chat (secret.js); "gallerytest" is the card test match (a normal CPU, + Custom card).
export const SECRET_BOSSES = [
  {
    id: "gallery",
    name: "Wiza",
    soul: "GALLERY",
    hp: "15+",
    secret: true,
    // Copied from py/gallery.py PASSIVE.
    passive: "At the start of the game, gain {{HP}} equal to the number of cards in your deck.<br>{{KW:TURN_END}}: Give all cards without {{KW:BALANCE}} in your hand +1 {{KW:BALANCE}}.<br>Bad Time Exclusive - The Power of Cardifacts Shines within you!",
  },
  { id: "gallerytest", name: "Gallery card test", soul: "GALLERY", hp: 30, secret: true, test: true },
];

export function bossById(id) {
  return BOSSES.find((b) => b.id === id) || SECRET_BOSSES.find((b) => b.id === id) || null;
}
