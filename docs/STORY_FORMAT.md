# Story format

A story is one JSON file. This is a complete one:

```json
{
 "title": "The Note",
 "cast": {
  "mara": {"build": "b", "height": "adult", "skin": "C98A5E", "hair": "bun", "hair_color": "2A1B16",
           "outfit": "coat", "top": "3C7F88", "legs": "3A3440", "accent": "F2C14E", "voice": "af_bella"},
  "otis": {"build": "a", "height": "tall", "skin": "F0C6A0", "hair": "short", "hair_color": "8A8F98",
           "outfit": "suit", "top": "4A4F63", "legs": "2C3344", "accent": "9C3B32", "voice": "bm_george"}
 },
 "things": {"memo": {"is": "note", "text": "FLOOR 0 IS CLOSED"}},
 "scenes": [
  {"place": "office", "light": "night", "music": "tense", "people": ["otis"], "things": ["memo"], "beats": [
   {"say": "Mara works nights on a floor that does not exist.", "who": "mara", "does": "arrives"},
   {"say": "Read that before you touch anything.", "speaker": "otis", "who": "otis", "does": "talks", "to": "mara"},
   {"say": "It had her name on it.", "who": "mara", "does": "reads", "thing": "memo", "text": "MARA: DO NOT GO HOME"}
  ]}
 ]
}
```

## A beat

One beat is one spoken line, or a silent moment, and what is seen.

| Key | Meaning |
| --- | --- |
| `say` | The line. Leave it empty and give a `pause` in seconds for a silent moment |
| `speaker` | Who says it. Without it, the narrator does |
| `who`, `does` | Who is shown, and what they do |
| `to` | The person or thing it is done to |
| `thing` | The prop that is read, shown, given or taken |
| `text` | New writing on that prop. It stays until changed |
| `feeling`, `others_feel` | Faces. Each action has a sensible default |
| `shot` | `wide`, `two`, `over`, `close`, `low`, `high`, `detail`. Leave it out and the director decides |
| `effect` | `lights_out`, `flicker`, `flash`, `shake` |
| `crowd` | 0 to 9 people in the background |

## A scene

| Key | Meaning |
| --- | --- |
| `place`, `light` | Where and in what light |
| `people` | Everybody who is there when the scene starts, silent ones too. Others walk in when they first act |
| `seated` | Who sits from the start |
| `things` | Props that are there. Small ones lie on a table |
| `music` | `calm`, `tense`, `playful`, `sad`, `wonder`, `none` |

`"signs": {"company": "LOST PROPERTY"}` at the top level rewrites a sign on a wall. The names are in the place files.

## Add a place

Copy a file in `plotreel/places/`, give it a new name and change the furniture. It is available at once. Coordinates are `[right, away from the camera, up]`, and an adult is about 5 units tall.

## Add an action

Add one entry to `VERBS` in `plotreel/director/vocabulary.py`. It names gestures from `plotreel/stage/acting.py` with their timing, the reaction of the other person and the cameras to try first.
