/* The playtest bot's boss player: it looks before it leaps.
 *
 * A few times a second it takes the game as it stands, tries a couple of hundred short plans (runs, jumps, rolls,
 * blows, plunges, dashes, spells) by playing each one ahead with the real game logic, and starts on the best.
 * So that what it can beat says something about what a person can beat, it is held back the way a person is:
 *
 *  - it reacts late: a plan starts DUEL_REACT ticks after the moment it was made from (BOT_REACT=n; 12 = 240 ms);
 *  - it only knows what it has been shown: until a boss begins his wind-up, the plans are tried against a boss
 *    who goes on stalking, so an attack without a long enough wind-up hits it as it would hit a person;
 *  - BOT_SLOP=n (percent) makes its hands unsure too, and BOT_PLANS=n has it think of fewer ways out.
 *
 * BOT_DODGE=1: it never strikes, only stays out of harm's way for a minute (BOT_PHASE2=1: with the boss at his
 * fiercest). A fair fight leaves it all but unhurt: every attack has a way out that can be seen in time.
 *
 * It keeps a tally of what hit it (BOT_HITS=1 prints it). A "surprise" is a hit no plan of its had seen coming when
 * it committed to it: too short a tell. A "forced" one it saw, and found no way out of: too tight a pattern.
 */
#ifndef DUEL_H
#define DUEL_H

#define DUEL_REACT   12     /* ticks between seeing and doing */
#define DUEL_STEP    6      /* ticks between plans */
#define DUEL_AHEAD   72     /* ticks a plan is played ahead, */
#define DUEL_PLANS   220    /* and how many are tried each time */

/* the inputs for this tick of a boss fight */
int duel_input(Game *g);
/* a new fight (or a new life in it) begins */
void duel_reset(unsigned seed);
/* call after every game_tick of a fight: watches for hits */
void duel_watch(const Game *before, const Game *after);
void duel_report(void);

#endif
