from collections import deque
import math
import pygame as pg
from doomsettings import (SOUNDS, H_WIDTH, HEIGHT, SCALE, PLAYER_STEP_FREQUENCY,
                           WEAPON_BOB_X_AMPLITUDE, WEAPON_BOB_Y_AMPLITUDE,
                           WEAPON_Y_OFFSETS, WEAPON_AMMO_TYPE, AUTO_FIRE_WEAPONS,
                           FLASH_OVER_IDLE_WEAPONS)
from sounds import SoundEffect

class Weapon:
    def __init__(self, engine):
        self.engine = engine
        self.sprite_bases = {
            "none":            "PUN",
            "chainsaw":        "SAW",
            "pistol":          "PIS",
            "shotgun":         "SHT",
            "chaingun":        "CHG",
            "rocket_launcher": "MIS",
        }
        self.weapon_sprites = {}
        self.muzzle_flash_sprites = {}
        for k, v in self.sprite_bases.items():
            # Exclude the idle GA0 frame — it's used for display only, not animation
            self.weapon_sprites[k] = deque([s for s in self.engine.view_renderer.sprites
                                            if s.startswith(f"{v}G") and not s.endswith("GA0")])
            self.muzzle_flash_sprites[k] = deque([s for s in self.engine.view_renderer.sprites if s.startswith(f"{v}F")])
        self.shooting = False
        self.reloading = False
        self.animation_time_prev = pg.time.get_ticks()
        self.animation_trigger = False
        self.animation_time = 30 
        self.frame_counter = 0
        self.sound_effects = {}
        for type in self.sprite_bases:
            if type in SOUNDS:
                self.sound_effects[type] = SoundEffect(SOUNDS[type], self.engine)
        self.current_weapon = "pistol"
        self.x_bob_offset = 0
        self.y_bob_offset = 0
        self.pos = (0,0)
        self.positions = []
        self.current_sprite_names = ["PISGA0"]
        self.current_sprites = []

    def update(self):
        self.set_current_sprite()
        self.set_weapon_offsets()
        self.set_sprite_position()
        self.check_animation_time()
        self.animate_shot()
        self.check_auto_fire()

    def animate_shot(self):
        if self.reloading or self.shooting:
            if self.animation_trigger:
                self.frame_counter += 1


    def set_sprite_position(self):
        """
        Work out where to draw each image in current_sprites.

        The weapon's idle frame (e.g. PISGA0) is centred horizontally and sits on
        top of the status bar. Every other image (recoil frames, muzzle flash) is
        placed relative to the idle frame using the difference between its WAD
        patch offsets and the idle frame's, which is how Doom lines them up.
        """
        if len(self.current_sprites) == 0:
            return
        sprites = self.engine.view_renderer.sprites
        offsets = self.engine.view_renderer.asset_data.sprite_offsets
        idle_name = f"{self.sprite_bases[self.current_weapon]}GA0"
        idle_img = sprites[idle_name]
        idle_left, idle_top = offsets.get(idle_name, (0, 0))

        idle_x = H_WIDTH - idle_img.get_width() // 2 + self.x_bob_offset
        idle_y = (HEIGHT - idle_img.get_height()
                  - self.engine.view_renderer.status_bar.get_height()
                  + self.y_bob_offset
                  + self.engine.player.weapon_y_offset
                  + WEAPON_Y_OFFSETS.get(self.current_weapon, 0))

        self.positions = []
        for name in self.current_sprite_names:
            left, top = offsets.get(name, (idle_left, idle_top))
            self.positions.append((idle_x + (idle_left - left) * SCALE,
                                   idle_y + (idle_top - top) * SCALE))
        self.pos = self.positions[0]

    def set_current_sprite(self):
        if not self.shooting and not self.reloading:
            sprite_name = f"{self.sprite_bases[self.current_weapon]}GA0"
            self.set_sprites([sprite_name])
        if self.shooting:
            flash_sprites = self.muzzle_flash_sprites[self.current_weapon]
            flash_over_idle = self.current_weapon in FLASH_OVER_IDLE_WEAPONS
            if self.frame_counter >= len(flash_sprites):
                self.shooting = False
                self.reloading = True
                if flash_over_idle:
                    # recoil frames weren't shown during the flash, so play them all
                    self.frame_counter = 0
            elif flash_over_idle:
                base_sprite_name = f"{self.sprite_bases[self.current_weapon]}GA0"
                flash_sprite_name = flash_sprites[self.frame_counter]
                self.set_sprites([base_sprite_name, flash_sprite_name])
            else:
                wsp = self.weapon_sprites[self.current_weapon]
                base_sprite_name = wsp[self.frame_counter % max(1, len(wsp))]
                flash_sprite_name = flash_sprites[self.frame_counter]
                self.set_sprites([base_sprite_name, flash_sprite_name])
        if self.reloading:
            wsp = self.weapon_sprites[self.current_weapon]
            if self.frame_counter >= len(wsp):
                self.reloading = False
                self.frame_counter = 0
            else:
                base_sprite_name = wsp[self.frame_counter]
                self.set_sprites([base_sprite_name])

    def set_sprites(self, names):
        """Set the images to draw this frame (weapon first, then any muzzle flash)."""
        self.current_sprite_names = names
        self.current_sprites = [self.engine.view_renderer.sprites[n] for n in names]

    def play_sound(self):
        current_weapon = self.engine.player.current_weapon
        if current_weapon in self.sound_effects:
            self.sound_effects[current_weapon].play()

    def check_animation_time(self):
        self.animation_trigger = False
        time_now = pg.time.get_ticks()
        if time_now - self.animation_time_prev > self.animation_time:
            self.animation_time_prev = time_now
            self.animation_trigger = True


    def check_auto_fire(self):
        if self.current_weapon not in AUTO_FIRE_WEAPONS:
            return
        if self.engine.talk_mode or self.engine.debug_mode:
            return
        if self.shooting or self.reloading:
            return
        if not pg.mouse.get_pressed()[0]:
            return
        ammo_type = WEAPON_AMMO_TYPE.get(self.current_weapon)
        if ammo_type and self.engine.player.ammo[ammo_type] <= 0:
            return
        self.play_sound()
        self.shooting = True
        self.frame_counter = 0
        if ammo_type:
            self.engine.player.ammo[ammo_type] -= 1

    def set_weapon_offsets(self):
        """
        Horizontal and vertical 'weapon bob' - sinusoidal oscillation
        """
        self.x_bob_offset = WEAPON_BOB_X_AMPLITUDE * math.sin(self.engine.player.step_phase * PLAYER_STEP_FREQUENCY)
        self.y_bob_offset = WEAPON_BOB_Y_AMPLITUDE * math.cos(self.engine.player.step_phase * PLAYER_STEP_FREQUENCY)
        