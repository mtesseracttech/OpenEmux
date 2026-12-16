"""The library side of a received transfer, over the real managers (#589).

``receive.IncomingTransfer`` reaches favorites and the per-game overrides only
through a :class:`receive.LibraryHooks`; this is the one the app passes in.
"""

from openemux.core.share.receive import LibraryHooks


class ManagerLibraryHooks(LibraryHooks):
    def __init__(self, playlists, config, game_info=None, on_game_info=None, save_cards=None,
                 play_history=None, dispatch=None):
        self.playlists = playlists
        self.config = config
        #: The Dreamcast card store (issue 1213), told of a received card.
        self.save_cards = save_cards
        self.game_info = game_info
        #: ``on_game_info(rom_path)`` after a game's info changed, so the
        #: library can show it (called from the transfer's thread).
        self.on_game_info = on_game_info
        #: The app's ``PlayHistory`` (issue 1336). It has no lock and the UI
        #: reads it, so ``dispatch(func, *args)`` runs the write on the UI's
        #: thread; without one it runs here.
        self.play_history = play_history
        self.dispatch = dispatch

    def set_favorite(self, rom_path):
        # Adds only: a game the receiver already has and did not favorite
        # gains the star, and one it favorited keeps it.
        if not self.playlists.is_favorite(rom_path):
            self.playlists.toggle_favorite({"path": str(rom_path)})

    def set_cartridge_color(self, rom_path, console, color_id):
        self.config.set_rom_cartridge_color(str(rom_path), console, color_id)

    def set_core(self, rom_path, core_filename):
        self.config.set_rom_core(str(rom_path), core_filename)

    def set_shader(self, rom_path, console, shader_id):
        self.config.set_rom_shader(str(rom_path), console, shader_id)

    def set_game_info(self, rom_path, info):
        # Empty fields only: what the receiver typed about its own copy wins.
        if self.game_info is not None:
            changed = self.game_info.merge_lookup(str(rom_path), info)
            if changed and self.on_game_info is not None:
                self.on_game_info(str(rom_path))

    def link_save_card(self, rom_path, card_path):
        if self.save_cards is not None:
            self.save_cards.link(str(rom_path), card_path)

    def set_play_time(self, rom_path, seconds):
        if self.play_history is None:
            return
        if self.dispatch is None:
            self._set_play_time(str(rom_path), seconds)
        else:
            self.dispatch(self._set_play_time, str(rom_path), seconds)

    def _set_play_time(self, rom_path, seconds):
        # A game with time of its own keeps it: the merge waits on issue 1336.
        if self.play_history.play_seconds(rom_path) > 0:
            return
        self.play_history.update_many({rom_path: {"play_seconds": float(seconds)}})
