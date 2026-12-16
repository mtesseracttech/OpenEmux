"""The library hooks a received game reaches the managers through (#589)."""

import unittest
from pathlib import Path
from unittest import mock

from openemux.core.share.library_hooks import ManagerLibraryHooks


class ManagerLibraryHooksTests(unittest.TestCase):
    def setUp(self):
        self.playlists = mock.Mock()
        self.config = mock.Mock()
        self.hooks = ManagerLibraryHooks(self.playlists, self.config)
        self.path = Path("/roms/SFC/Game.sfc")

    def test_a_favorite_is_added(self):
        self.playlists.is_favorite.return_value = False
        self.hooks.set_favorite(self.path)
        self.playlists.toggle_favorite.assert_called_once_with({"path": "/roms/SFC/Game.sfc"})

    def test_a_favorite_already_there_is_never_toggled_off(self):
        self.playlists.is_favorite.return_value = True
        self.hooks.set_favorite(self.path)
        self.playlists.toggle_favorite.assert_not_called()

    def test_overrides_pass_through(self):
        self.hooks.set_cartridge_color(self.path, "SFC", "red")
        self.hooks.set_core(self.path, "snes9x_libretro.so")
        self.hooks.set_shader(self.path, "SFC", "crt")
        self.config.set_rom_cartridge_color.assert_called_once_with("/roms/SFC/Game.sfc", "SFC", "red")
        self.config.set_rom_core.assert_called_once_with("/roms/SFC/Game.sfc", "snes9x_libretro.so")
        self.config.set_rom_shader.assert_called_once_with("/roms/SFC/Game.sfc", "SFC", "crt")

    def test_game_info_fills_the_empty_fields_only(self):
        store = mock.Mock()
        hooks = ManagerLibraryHooks(self.playlists, self.config, store)
        hooks.set_game_info(self.path, {"developer": "Square"})
        store.merge_lookup.assert_called_once_with("/roms/SFC/Game.sfc", {"developer": "Square"})

    def test_changed_game_info_is_announced(self):
        store = mock.Mock()
        seen = []
        hooks = ManagerLibraryHooks(self.playlists, self.config, store, on_game_info=seen.append)
        store.merge_lookup.return_value = ["developer"]
        hooks.set_game_info(self.path, {"developer": "Square"})
        store.merge_lookup.return_value = []
        hooks.set_game_info(self.path, {"developer": "Square"})
        self.assertEqual(seen, ["/roms/SFC/Game.sfc"])
        ManagerLibraryHooks(self.playlists, self.config, store).set_game_info(self.path, {"a": "b"})

    def test_game_info_without_a_store_is_dropped(self):
        self.assertIsNone(self.hooks.set_game_info(self.path, {"developer": "Square"}))

    def test_a_received_card_is_linked(self):
        cards = mock.Mock()
        hooks = ManagerLibraryHooks(self.playlists, self.config, save_cards=cards)
        hooks.link_save_card(Path("/roms/DC/Taxi.chd"), Path("/roms/DC/MK-51035.A1.bin"))
        cards.link.assert_called_once_with("/roms/DC/Taxi.chd", Path("/roms/DC/MK-51035.A1.bin"))
        self.hooks.link_save_card(self.path, Path("/roms/x.A1.bin"))  # no store: nothing


if __name__ == "__main__":
    unittest.main()


class PlayTimeTests(unittest.TestCase):
    """A received game's play time (issue 1336)."""

    def setUp(self):
        from openemux.core.play_history import PlayHistory

        import tempfile
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.history = PlayHistory(Path(directory.name) / "play_history.json")
        self.path = Path("/roms/SFC/Game.sfc")

    def test_a_game_with_no_time_gets_the_senders(self):
        hooks = ManagerLibraryHooks(mock.Mock(), mock.Mock(), play_history=self.history)
        hooks.set_play_time(self.path, 5400)
        self.assertEqual(self.history.play_seconds(str(self.path)), 5400.0)
        self.assertEqual(self.history.play_count(str(self.path)), 0)

    def test_a_game_with_time_of_its_own_keeps_it(self):
        self.history.record_play_time(str(self.path), 60)
        hooks = ManagerLibraryHooks(mock.Mock(), mock.Mock(), play_history=self.history)
        hooks.set_play_time(self.path, 5400)
        self.assertEqual(self.history.play_seconds(str(self.path)), 60.0)

    def test_the_write_runs_where_dispatch_says(self):
        queued = []
        hooks = ManagerLibraryHooks(mock.Mock(), mock.Mock(), play_history=self.history,
                                    dispatch=lambda func, *args: queued.append((func, args)))
        hooks.set_play_time(self.path, 5400)
        self.assertEqual(self.history.play_seconds(str(self.path)), 0.0)
        func, args = queued.pop()
        func(*args)
        self.assertEqual(self.history.play_seconds(str(self.path)), 5400.0)

    def test_without_a_history_nothing_happens(self):
        dispatch = mock.Mock()
        ManagerLibraryHooks(mock.Mock(), mock.Mock(), dispatch=dispatch).set_play_time(self.path, 5400)
        dispatch.assert_not_called()
