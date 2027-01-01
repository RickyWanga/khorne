# How khorne should look

Open `index.html` in a browser. Everything here is a mockup with made-up agents and chats. What came of it
is in `app/`; where the two differ, the app is right. `banner.html` makes the banner of the readme.

## Champions

Every agent is a champion from an engraving, and its **state is its color**: dark at rest, blood at work, bone
when it needs you. You can tell from across the room who is waiting.

It comes in two looks, loud and quiet. They share the rooms, the keys and the words; only the volume differs. The quiet one is what
khorne begins with. It goes further than turning the loud one down, and has a part of its own below. Each can be dark or light. In
the light the ground is paper, the figures are printed in black and in blood, and nothing is grey that says what there is to do.

### Loud

It has two halves. Where one chooses it is loud: the first page and everything left of the chat. Where one reads or writes it is
calm. In the code these are `Look.ink` and `Look.calm`, and whoever draws something is given one of the two. Until 0.6.2 the calm half
was a look of its own, called moderate, with a first page and a rail of its own.

| | |
|---|---|
| Idea | posters: the whole plate takes the state's color |
| First page | slanted plates, the one who needs you gets the most room, the name stands behind the figure |
| Agents beside the chat | plates over the full height, 104 wide; below them signs for the groups, the projects, the library, the routines and the settings, and one that hides the list, all on one line down the middle. The pointer lays bone under a sign, which goes on over the list with its name and its keys |
| List | 280 wide, or as wide as somebody makes it; chosen row and "New chat" are slabs of blood |
| Your messages | a shade lighter than the ground |
| Asking for permission | black on bone on a poster, a bone outline in a chat |
| Viewer | dark, on a hairline |
| Settings | the champion they are about in the dark, behind the title |
| The library | things hang straight, papers are dark |
| A number that is looked at | a shade lighter with a red edge |
| Large type | names, titles and headings; on posters and in the list buttons as well |
| Print grain | on posters and plates |

What both of them keep:

- The list is flat with plain headings, as in the first Hermes Desktop. Agents are never nested in it.
  Only chats that were branched off each other are: they stand below the one they come from, moved in a little and with a thin
  line to it, all of them where the newest is. A fork that works, asks or is pinned stands with such chats and has the sign of a
  branch. What is folded away is counted beside the title, in red when something in there is new.
  Whoever wants the list as flat as it was turns the tree off, on the page that says how khorne looks.
- The list lies on another ground than the chat, in both looks and by day as well: a step one sees without looking for it, about four or
  five of a hundred from black to white. What is read on either of them keeps its contrast.
- A button that decides something never moves while the pointer is on its way to it.
- There is one place for settings, where the list of chats is otherwise: those of an agent, those of all agents, and those of
  khorne, with one field to find any of them.
- A project is not a level in the list. It is something one looks at, and then the first page and every list are about nothing
  else until one looks at everything again. Its name stands in the bar for as long.
- What can be taken back has its way back beside it, where the change is seen, and says what will become of new files.
- Everything has a word in every language, and the words decide how wide something is. Nothing is said by a picture alone:
  a sign without a word says its name when the pointer is there. And no sentence is put together from pieces.
- What is secret is typed on the card that asks for it, as dots, and nowhere else.
- Tool steps stand small in the margin, beside the text they led to. In a group everybody has their face there, and the steps
  are counted.
- A thing in the library looks like what is in it: a paper by its first lines, a sound by its waves, a page of the web by
  whose it is. What is alike and from one chat lies on a pile.
- What an agent thinks is pale, three lines of it at most while it does, with a fourth that fades away above them, and gone into the margin
  once it says something.
- On red everything is black, or bone: what matters less is lighter in weight, and not in color, as black that is half seen through is no longer
  read there.
- What is mixed with a ground, such as the lines of a file that are new or gone, is mixed the way the eye sees it. Seen through, the same color
  is far too strong by night and next to nothing by day.
- At the edge of a long chat each message of one's own is a short mark, the one that is looked at longer and red. What they say
  comes out beside them while the pointer is there.
- A file as it was is shown as what has become of it since: what is red is gone, what is green has come.
- A setting in an answer looks like one on its page. Only what does no harm can be changed there, as it was a model that wrote it down;
  for all else there is a button that leads to its page.
- An agent that is out of sight is behind the others everywhere, and is told of when it needs somebody.
- The microphone is open only while waves are seen.
- Digits that count do not dance: they all have the same width.
- Charts have one color, blood, and few lines. What the pointer is on is said in words above the chart, in a line that is
  always there, and every number can be copied.
- Red is never what broke. That is orange, and says so in words.

### Quiet

This one is for whoever wants none of that. It began with a mockup for a calmer Hermes Desktop by Christian Lutz
(<https://claude.ai/artifact/3xT5WqoDNn4uZLxrRE6v5z>), and takes over how it is built rather than each color of it. What it has of its own is in
`app/plain.blood`: in the code it is called plain, as that is what it was called first.

- Two columns: the list and the chat. There is no rail. Whom one is with stands above the list, and a click on that leads to
  the others, each with how it is. The line below it says whether another one needs somebody.
  Below that are the groups, the skills of the agent and the library, and at the foot a gear for the settings, a clock for the
  routines and a dial for the usage, with how much is left of the plan the next message goes on. The projects are
  behind the name as well. Nothing above the chats comes and goes: what is wrong with an agent stands beside the gear.
- The list is always there, beside the library as well. It is gone only when somebody puts it away.
- The settings are a window of their own over whatever is looked at, with a list of their pages. What is behind it stays as it is, and
  a click there shuts them. When a page shows a file, that has its room at the right. In a window narrower than 760 they take all of it.
- One bar. Its left part belongs to the list, its right part to the chat: what it is called, what it has changed, and how
  full it is. The model and the effort belong to the message.
- The message has a frame of its own. At its left are signs for what is added to it, at its right one button for what works on
  it, and the one that sends it. The button says which model that is, whose it is, and how long it thinks, as bars that
  get higher.
- Behind that button models are looked at by who offers them. They stand at the left, each with what is left of the plan or how
  many models there are, and before them those that are liked best; at the right are the models of one of them. Whatever is typed
  is looked for among all of them, and what is found stands below whose it is. Above that is how long it thinks, as a scale, the
  redder the longer. In the other looks the page with all models has a heading for each who offers some.
- A model is called what people call it, everywhere: `Claude Opus 5.6`. What Hermes calls it is for whoever rests the pointer
  on it. How much it can keep in mind is a number in a column of its own with one heading, never a part of the name, and only
  where it is known. One that comes in several sizes is one line, on which the size is chosen; that in use is red.
- A sign without a word says what it is, and its key, once the pointer rests on it. From one to the next it does so at once.
- Greys with a little warmth. Red is the only color, and only where something happens, is new, or can be done. What needs
  somebody is bright, as in the other looks, and orange is what broke.
- One family of letters, few sizes. Nothing is in capitals, slanted for the looks of it, or engraved larger than a face.
- The words are at most 640 wide and stand in the middle. What an agent has done is one line above them.
- Corners are round. The one of the message and the buttons in it share a center. In the loud look nothing is round, menus and cards neither.
- What is looked for with `Ctrl K` is a card over whatever is looked at, as the settings are.
- From one message to the next it is about 30, whoever speaks. What can be done with a message comes out in that gap.

`champions.html` holds the structure and the loud look, `quiet.css` everything that is different in the moderate one.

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
