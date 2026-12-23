"""The standard example stories for the cartoon writer and its judge, used until Connor has approved enough of his own.

Each one is built differently on purpose. With a single example the writer copied its plot (2026-12-22); with several, what they
share is only how they sound. learn.examples() puts Connor's approved scripts in front of these."""

STORIES = [
    # Connor watched this one and liked it (2026-12-22)
    ("one small accident, and every helper who turns up makes it bigger; the end proves the first worry was right for the wrong reason",
     """You burn one slice of toast, and that would be completely fine, except your landlord swore that if that smoke alarm goes off
one more time, you're out on the street. So you panic and grab a hammer, because nobody can hear an alarm that's in pieces,
and you swing it so hard that you miss the alarm completely and go straight through the water pipe. Now, the good news is the
toast is out. The bad news is your kitchen's filling up like a fucking bathtub, so you open the door to let the water out,
and it leaves, very politely, straight into your neighbor's living room. She's standing there in her robe, up to her knees,
holding her cat, and you tell her it's a free pool, because honestly, what else are you going to say? So she calls the cops.
The cops show up, see a river coming out of your front door, and call the fire department, who hear the word fire and send
the biggest truck they've got, which would be great, except your street is a lake now, so the truck doesn't really park, it
floats. It floats right through the supermarket, so now everyone's in there grabbing free pizza, and a guy you've never met
is hugging you and calling you a hero. By the morning the entire town is underwater, the lights are out from here to the
airport, and here comes your landlord, wading up the road in his good suit, and you're thinking, okay, that's it, I live in a
box now. But he looks at the town, he looks at you, and he says, well, at least the goddamn smoke alarm didn't go off. And
somewhere behind you, very quietly, the toaster pops."""),
    ("one lie, and every new lie has to protect the last; it never leaves the office, and the end shows somebody else had the same secret",
     """You call in sick to go to a baseball game, and that's fine, everybody does it, except the guy on the giant screen, forty
feet tall with nacho cheese on his chin, is you. So your boss calls, and you tell him that's your twin brother, and he loves that,
because he's a twin too, and he'd like your brother to come in for a job. So you shave off your eyebrows and borrow a suit, and
you interview at your own office as a man named Rick, and oh no. Oh no, Rick is incredible. Rick gets the job! So now you're
working two desks, and every time the boss walks by you dive under one and pop up at the other in a different jacket, and you
haven't eaten since Tuesday, because goddamn Rick keeps taking your lunch break. And then Rick gets promoted, so Rick's your
supervisor now, and the first thing the boss wants is for Rick to fire that lazy brother of his. So you're alone in a meeting
room, screaming at an empty chair, and you're actually crying, because you had it coming, and Rick's being really nice about it.
And that's when the door opens, and it's the boss, and he looks at you, and he looks at the chair, and he closes the door very
gently behind him, and he says, it's okay, buddy. I don't have a twin either."""),
    ("too polite to correct a tiny mix-up, so it carries you further and further away; the end is the opening again with the roles swapped",
     """You wave back at a woman across the street, except she was waving at the guy behind you, and that's okay, nobody saw that,
you just keep your arm up like you meant it, until a cab thinks it's for him and pulls over. So you get in, because he looks so
happy about it, and he asks where to, and you panic and say the airport, and he drives so fast and he's so proud of himself that
you can't tell him, so you go inside and stand in a line, just to look busy, and oh shit, the line has an end! And the lady at
the end of it is so nice that you buy a ticket to Norway. Norway! You don't even own a coat! So now you're on a plane next to a
man with a photo of a cousin he's never met, and he looks at the photo, and he looks at you, and he starts to cry, and you're not
a monster, so you hug him. And that's how you end up at a wedding in the snow, in somebody's sweater, giving a speech to four
hundred people whose names you can't say, and they love you, they've named a goddamn goat after you, and you have got to get out
of here. So you sneak out the back and run down to the road, and there's one car coming, thank god, so you throw your arm up as
high as it'll go. And on the other side of the road, a woman you've never seen before waves back."""),
]
STORIES = [(shape, " ".join(text.split())) for shape, text in STORIES]
