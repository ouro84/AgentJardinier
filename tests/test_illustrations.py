"""Species illustrations: keys, prompts, store, retries and the quota stop.
Zero network: the generator is a fake."""

import pytest

from agentjardinier.illustrations import (
    STYLES,
    CloudflareGenerator,
    GenerationError,
    IllustrationService,
    IllustrationStore,
    QuotaError,
    build_prompt,
    cle_espece,
)


class FakeGenerator:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        outcome = self.outcomes.pop(0) if self.outcomes else b"PNG"
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _service(tmp_path, *outcomes, delays=(1.0, 2.0)):
    waits = []
    generator = FakeGenerator(*outcomes)
    service = IllustrationService(
        IllustrationStore(tmp_path / "illustrations"),
        generator,
        retry_delays=delays,
        wait=lambda seconds: waits.append(seconds) or False,
    )
    return service, generator, waits


def test_key_is_the_normalised_binomial():
    assert cle_espece("Epipremnum aureum") == "epipremnum_aureum"
    assert cle_espece("  Zamioculcas  zamiifolia 'Raven' ") == "zamioculcas_zamiifolia"
    assert cle_espece("Épipremnum Aureum") == "epipremnum_aureum"


def test_prompt_names_the_species_and_frames_a_landscape():
    for style in STYLES:
        prompt = build_prompt("Epipremnum aureum", style)
        assert "Epipremnum aureum" in prompt
        assert "16:9" in prompt and "middle third" in prompt
        assert "No text" in prompt


def test_both_styles_are_generated_and_stored(tmp_path):
    service, generator, _ = _service(tmp_path, b"A", b"P")
    assert service.generate_species("Epipremnum aureum") is True
    assert service.store.styles_of("epipremnum_aureum") == ["aquarelle", "photo"]
    assert service.store.path("epipremnum_aureum", "aquarelle").read_bytes() == b"A"
    assert len(generator.prompts) == 2


def test_failures_are_retried_with_growing_delays(tmp_path):
    service, generator, waits = _service(
        tmp_path, GenerationError("boom"), GenerationError("boom"), b"A", b"P"
    )
    assert service.generate_species("Epipremnum aureum") is True
    assert waits == [1.0, 2.0]
    assert len(generator.prompts) == 4


def test_gives_up_after_the_last_retry(tmp_path):
    service, _, waits = _service(tmp_path, *[GenerationError("x")] * 3, b"P")
    assert service.generate_species("Epipremnum aureum") is False
    assert service.store.styles_of("epipremnum_aureum") == ["photo"]
    assert waits == [1.0, 2.0]


def test_quota_stops_everything_without_retrying(tmp_path):
    service, generator, waits = _service(tmp_path, QuotaError())
    assert service.generate_species("Epipremnum aureum") is False
    assert waits == [] and len(generator.prompts) == 1


def test_existing_images_are_not_generated_again(tmp_path):
    service, generator, _ = _service(tmp_path, b"P")
    service.store.write("epipremnum_aureum", "aquarelle", b"OLD")
    service.generate_species("Epipremnum aureum")
    assert service.store.path("epipremnum_aureum", "aquarelle").read_bytes() == b"OLD"
    assert len(generator.prompts) == 1


def test_regenerate_drops_both_images_and_requeues(tmp_path):
    service, _, _ = _service(tmp_path)
    for style in STYLES:
        service.store.write("epipremnum_aureum", style, b"OLD")
    service.regenerate("Epipremnum aureum")
    assert service.store.styles_of("epipremnum_aureum") == []
    assert service._queue.qsize() == 1


def test_ensure_skips_complete_species_and_queues_each_species_once(tmp_path):
    service, _, _ = _service(tmp_path)
    service.ensure("Epipremnum aureum")
    service.ensure("Epipremnum aureum 'Marble'")  # same key
    assert service._queue.qsize() == 1
    for style in STYLES:
        service.store.write("codiaeum_variegatum", style, b"X")
    service.ensure("Codiaeum variegatum")
    assert service._queue.qsize() == 1


def test_sweep_queues_the_species_of_the_inventory(tmp_path):
    service, _, _ = _service(tmp_path)
    service.bind(lambda: ["Epipremnum aureum", "Zamioculcas zamiifolia"])
    service.sweep()
    assert service._queue.qsize() == 2


def test_disabled_service_does_nothing(tmp_path):
    service = IllustrationService(IllustrationStore(tmp_path), None)
    service.ensure("Epipremnum aureum")
    service.regenerate("Epipremnum aureum")
    assert service.enabled is False and service._queue.qsize() == 0


def test_cloudflare_generator_maps_errors(monkeypatch):
    import httpx

    def fake_post(status, **kwargs):
        def post(*args, **kw):
            return httpx.Response(status, content=b"x", headers={"content-type": "image/png"})

        return post

    generator = CloudflareGenerator("acc", "tok")
    monkeypatch.setattr(httpx, "post", fake_post(429))
    with pytest.raises(QuotaError):
        generator.generate("p")
    monkeypatch.setattr(httpx, "post", fake_post(500))
    with pytest.raises(GenerationError):
        generator.generate("p")
    monkeypatch.setattr(httpx, "post", fake_post(200))
    assert generator.generate("p") == b"x"
