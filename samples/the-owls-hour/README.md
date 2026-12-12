# The Owl's Hour

[Full film with sound](https://raw.githubusercontent.com/odinfree/zagreus-film-studio-public/main/samples/the-owls-hour/the-owls-hour.mp4) · [Local MP4](the-owls-hour.mp4) · 1:36 · 1920 × 1080 · 24 fps · stereo

In the left panel of Hieronymus Bosch's *The Garden of Earthly Delights*,
an owl peers out of a hole in a pink fountain. What would you see if you
could fly around the back?

## Watch the owl at 0:48

The camera skims the lake and stops in front of the owl. On the first drum
hit the shell goes transparent, revealing brass rings turning inside.
Bosch painted the owl. The film imagines the mechanism.

Both shots use the same Three.js model. The second shot starts on the
owl's eyes, draws the fountain in translucent lines, then takes the camera
through the moving rings. Keeping the geometry fixed lets the lighting
change completely without losing the owl between shots.

The music follows the same clock. Each 12-second shot lasts 288 frames.
At 170 BPM that gives the drummer 34 beats, enough for eight bars of 4/4
and a two-beat fill into the next shot. The drum and bass break was
programmed in C++ and plays over the orchestra.

## Eight shots

| Start | What to look for | Picture |
|---|---|---|
| 0:00 | The shutters open and the camera enters the goldfinch's eye. | Three.js |
| 0:12 | A glass sphere drifts past on the way to the blue pavilion. | Seedance 2.5 |
| 0:24 | Silver fish swim through the air under the arches. | Seedance 2.5 |
| 0:36 | A flying fish crosses the lake in front of the pink fountain. | Three.js |
| 0:48 | The owl stays in view as the fountain opens into clockwork. | Three.js |
| 1:00 | Beyond the giant instruments, the Tree-Man looks back. | Seedance 2.5 |
| 1:12 | A bird on a bridge fills his pupil and the camera flies into the burning city. | Seedance 2.5 |
| 1:24 | The fires recede into the right panel and the shutters close. | Three.js |

## Credits

GPT-6.3 Astra coordinated the work in Codex using the Zagreus workflow.
Three.js rendered four shots. Atlas Cloud provided access to GPT Image 2.6
Sunburst for the landscape studies, Seedance 2.5 for four flights and
MiniMax Music 3.0 for two instrumental cues. The score also uses locally
synthesized instruments and sound effects. FFmpeg assembled the screening copy.

The painting is in the Museo Nacional del Prado, Madrid. The
[interior](https://commons.wikimedia.org/wiki/File:The_Garden_of_Earthly_Delights_by_Bosch_High_Resolution.jpg)
and [outer shutters](https://commons.wikimedia.org/wiki/File:El_Bosco_-_Tr%C3%ADptico_del_Jard%C3%ADn_de_las_delicias.jpg)
come from reproductions on Wikimedia Commons. The film includes nudity
from the original painting.

[Back to Zagreus Film Studio](../../README.md)
