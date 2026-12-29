# How khorne should look

Open `index.html` in a browser. Everything here is a mockup with made-up agents and chats. What came of it
is in `app/`; where the two differ, the app is right. `banner.html` makes the banner of the readme.

## Champions

Every agent is a champion from an engraving, and its **state is its color**: dark at rest, blood at work, bone
when it needs you. You can tell from across the room who is waiting.

It comes in two looks. They share the rooms, the keys and the words; only the volume differs. Each can be dark or light. In
the light the ground is paper, the figures are printed in black and in blood, and nothing is grey that says what there is to
do.

| | Loud | Quiet |
|---|---|---|
| Idea | posters: the whole plate takes the state's color | portraits in the dark: the state is the light on the figure |
| First page | slanted plates, the one who needs you gets the most room, the name stands behind the figure | the agents in a column at the left, and beside them what there is to do, in the order in which it matters: who needs you, what is new, who is at work and with what, what comes next |
| Agents beside the chat | plates over the full height, 104 wide | small pictures, 64 × 76, in a rail of 88 |
| List | 280 wide, or as wide as somebody makes it; chosen row and "New chat" are slabs of blood | 284 wide; chosen row is a shade lighter with a red edge |
| Your messages | blood with black text | a shade lighter than the ground |
| Asking for permission | a slab of bone | a bone outline |
| Viewer | bone paper with a slanted edge | dark, on a hairline |
| Settings | the champion they are about in a band of its color above the page | the champion in the dark, behind the title |
| The library | things hang aslant, papers are bone | things hang straight, papers are dark |
| A number that is looked at | a slab of blood | a shade lighter with a red edge |
| Large type | names, titles, headings, buttons | names and titles only |
| Print grain | yes | no |

What both keep:

- The list is flat with plain headings, as in the first Hermes Desktop. Agents are never nested in it.
- A button that decides something never moves while the pointer is on its way to it.
- There is one place for settings, where the list of chats is otherwise: those of an agent, those of all agents, and those of
  khorne, with one field to find any of them.
- A project is not a level in the list. It is something one looks at, and then the first page and every list are about nothing
  else until one looks at everything again. Its name stands in the bar for as long.
- What can be taken back has its way back beside it, where the change is seen, and says what will become of new files.
- Everything has a word in every language, and the words decide how wide something is. Nothing is said by a picture alone,
  and no sentence is put together from pieces.
- What is secret is typed on the card that asks for it, as dots, and nowhere else.
- Tool steps stand small in the margin, beside the text they led to. In a group everybody has their face there, and the steps
  are counted.
- A thing in the library looks like what is in it: a paper by its first lines, a sound by its waves, a page of the web by
  whose it is. What is alike and from one chat lies on a pile.
- The microphone is open only while waves are seen.
- Digits that count do not dance: they all have the same width.
- Charts have one color, blood, and few lines. What the pointer is on is said in words above the chart, in a line that is
  always there, and every number can be copied.
- Red is never what broke. That is orange, and says so in words.

`champions.html` holds the structure and the loud look, `quiet.css` everything that is different in the quiet one.

## Where things come from

- **Figures** (`../assets/champions/`): Hendrick Goltzius, *The Roman Heroes*, 1586. The Metropolitan Museum of Art,
  open access (CC0), objects 343570, 343571, 343572 and 343573. Each is cut into layers: `ink` (its lines), `body` (its
  shape, to be tinted) and `sky` (the lines behind it). `art/` has wide outlines with straight cuts, only for Riot.
- **Fonts** (`type/`), all under the SIL Open Font License, reduced to Latin: League Gothic, Hanken Grotesk, Geist
  Mono and IM Fell English for Champions; Archivo, Noto Serif, Noto Serif Display, Shippori Mincho and Manufacturing
  Consent for the ones on the shelf. Whose they are is in `type/OFL.txt`.

## On the shelf

`shelf/riot.html` (letters cut from newspapers, comic bubbles) and `shelf/verdict.html` (a command center) could
become themes one day.
