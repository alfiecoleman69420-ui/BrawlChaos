# BrawlChaos setup for Ben

Experimental offline-only build. The custom engine is required; stock Bifrost alone does not understand BrawlChaos commands.

1. Open https://github.com/alfiecoleman69420-ui/BrawlChaos/releases and download BrawlChaos.exe from release v0.6.4 or newer. The older v0.5.1 release does not contain the new direct controls.
2. Install Brawlhalla through Steam. Keep its current installation untouched.
3. In Game setup, install Bifrost Studio into a separate folder. The tested game version is 11.01.36. The matching custom BrawlChaos engine must be built locally from a compatible Bifrost installation; after Studio finishes building/installing that version, close the game and click **Build / install Chaos engine** in BrawlChaos v0.6.4. Wait for the success message. The installer requires the local Bifrost build kit and generated source folder. If these are missing, rebuild in Studio first. No proprietary compiled game files are included.
4. Select the separate Bifrost client and launch it. Start an offline Couch Party match.
5. Add rules for gifts, likes, comments or follows. Select the player slot. For temporary control effects, enter a duration in seconds (0.1–30); leave blank for the action default.
6. Select a rule and click Test selected. Arm automation when ready and connect your TikTok LIVE username. Add the overlay URL from Stream overlay to OBS as a browser source.
7. For normal matchmaking, close the separate game and choose Normal Steam Brawlhalla. Do not use the custom client for online matchmaking.

## Friends
- Same PC: connect their controllers and join Couch Party. Only the host needs BrawlChaos and the custom engine.
- Different PCs: native LAN/online multiplayer with this mod is not supported. Remote couch-play streaming may be an option but has not been verified; guests would need the relevant streaming client and controller.
- Do not install this mod into friends' normal Steam game.

