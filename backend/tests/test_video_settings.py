import pytest

from app.schemas import VideoGeneration



@pytest.mark.parametrize('model,duration', [('h3', 15), ('ltx25', 20), ('h3', .2), ('ltx25', .2)])
def test_video_duration_limits_accept_long_clips_and_short_previews(model, duration):
    assert VideoGeneration(model=model, prompt='A moving ocean wave', duration=duration).duration == duration


@pytest.mark.parametrize('model,duration', [('h3', 15.1), ('ltx25', 20.1)])
def test_video_duration_limits_reject_values_beyond_each_model(model, duration):
    with pytest.raises(ValueError):
        VideoGeneration(model=model, prompt='A moving ocean wave', duration=duration)


def test_video_frame_rates_and_reference_frames_are_model_specific():
    old = VideoGeneration(prompt='A moving ocean wave')
    assert (old.fps, old.generate_audio, old.last_frame_id) == (24, True, None)
    assert VideoGeneration(model='ltx25', prompt='A wave', fps=25, generate_audio=False).fps == 25
    assert VideoGeneration(prompt='A wave', last_frame_id='a'*32).last_frame_id == 'a'*32
    for values in ({'model': 'h3', 'fps': 25}, {'model': 'ltx25', 'fps': 30},
                   {'model': 'ltx25', 'last_frame_id': 'a'*32}, {'model': 'ltx25', 'asset_id': 'a'*32},
                   {'model': 'h3', 'last_frame_id': '../image.png'}):
        with pytest.raises(ValueError):
            VideoGeneration(prompt='A wave', **values)


def test_video_api_keeps_settings_and_checks_both_reference_frames(client, monkeypatch):
    from app import main
    from test_studio import upload

    first, last = upload(client, 'red'), upload(client, 'blue')
    queued = []
    def submit(payload, kind):
        queued.append((payload, kind))
        return {'id': 'c'*32, 'payload': payload, 'type': kind}
    monkeypatch.setattr(main.runtime, 'submit', submit)
    assert client.get('/api/v1/health').json()['video_settings_version'] == 1
    values = {'prompt': 'An ocean wave', 'duration': 15, 'fps': 24, 'generate_audio': False,
              'asset_id': first['id'], 'last_frame_id': last['id']}
    response = client.post('/api/v1/videos', json=values)
    assert response.status_code == 202
    assert queued[-1][1] == 'video'
    assert all(queued[-1][0][key] == value for key, value in values.items())
    assert client.post('/api/v1/videos', json={**values, 'last_frame_id': 'f'*32}).status_code == 404
    main.store.update('assets', last['id'], trashed_at='test')
    assert client.post('/api/v1/videos', json=values).status_code == 422
    main.store.update('assets', last['id'], trashed_at=None)
    main.store.update('assets', first['id'], trashed_at='test')
    assert client.post('/api/v1/videos', json=values).status_code == 422
    main.store.update('assets', first['id'], trashed_at=None)
    response = client.post('/api/v1/videos', json={'model': 'ltx25', 'prompt': 'A wave',
                                                'duration': 20, 'fps': 25, 'generate_audio': False})
    assert response.status_code == 202
    assert queued[-1][0]['duration'] == 20 and queued[-1][0]['fps'] == 25
    assert len(queued) == 2
