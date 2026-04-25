"""Non-GUI unit tests for MediaLibrary (runs in CI without a display)."""



from settings import MediaLibrary


def test_default_values():
    lib = MediaLibrary(files=[])
    assert lib.chaos_mode is False
    assert lib.chaos_count == 3


def test_to_dict_roundtrip():
    lib = MediaLibrary(files=["/a/b.mp4"], chaos_mode=True, chaos_count=5)
    d = lib.to_dict()
    assert d == {"files": ["/a/b.mp4"], "chaos_mode": True, "chaos_count": 5}
    restored = MediaLibrary.from_dict(d)
    assert restored == lib


def test_save_and_load_prunes_nonexistent(tmp_path):
    path = str(tmp_path / "lib.json")
    lib = MediaLibrary(files=["/foo/bar.mp4"], chaos_mode=True, chaos_count=2)
    lib.save(path)
    loaded = MediaLibrary.load(path)
    assert loaded.files == []
    assert loaded.chaos_mode is True
    assert loaded.chaos_count == 2


def test_save_and_load_real_file(tmp_path):
    real = str(tmp_path / "real.mp4")
    open(real, "w").close()
    path = str(tmp_path / "lib.json")
    lib = MediaLibrary(files=[real], chaos_mode=False, chaos_count=3)
    lib.save(path)
    loaded = MediaLibrary.load(path)
    assert loaded.files == [real]
    assert loaded == lib


def test_load_missing_file(tmp_path):
    path = str(tmp_path / "nonexistent.json")
    lib = MediaLibrary.load(path)
    assert lib.files == []
    assert lib.chaos_mode is False


def test_load_prunes_missing_files(tmp_path):
    path = str(tmp_path / "lib.json")
    real = str(tmp_path / "real.mp4")
    open(real, "w").close()
    lib = MediaLibrary(files=[real, "/definitely/does/not/exist.mp4"])
    lib.save(path)
    loaded = MediaLibrary.load(path)
    assert loaded.files == [real]


def test_load_corrupt_json(tmp_path):
    path = str(tmp_path / "bad.json")
    with open(path, "w") as f:
        f.write("not json {{{")
    lib = MediaLibrary.load(path)
    assert lib.files == []
