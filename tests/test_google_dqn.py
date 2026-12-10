"""A rede do navegador usa a observação do treino e não recebe ajuda oculta."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from snake_rl.browser import main
from snake_rl.google_dqn import load_google_policy
from snake_rl.live import VisualPilot
from snake_rl.observation import encode_observation


class GoogleDQNTests(unittest.TestCase):
    """Confere tradução de ações, contadores, recusa de modelos e dados ausentes."""

    def setUp(self):
        """Usa a mesma tela inicial e o mesmo perfil do piloto já validado."""
        self.root = Path(__file__).resolve().parents[1]
        self.config = json.loads((self.root/'examples/google-small-live.json').read_text())
        self.config['agent'] = 'dqn'
        self.profile = json.loads((self.root/'calibrations/google-score-all.json').read_text())
        with Image.open(self.root/'docs/images/google/control-regressions/start.jpg') as image:
            self.rgb = np.asarray(image.convert('RGB'))

    def test_model_receives_training_encoding_and_actions_become_arrows(self):
        """Esquerda relativa ao movimento para a direita vira seta para cima."""
        for action, key in ((0, 'ArrowRight'), (1, 'ArrowUp'), (2, 'ArrowDown')):
            policy = Mock(return_value=action)
            pilot = VisualPilot(self.config, self.profile, policy=policy)
            with patch('snake_rl.live.choose_direction', side_effect=AssertionError('BFS indevido')):
                event = pilot.process(self.rgb, 0)
            expected = encode_observation(pilot.board, ((3, 4), (2, 4), (1, 4)), (7, 4), 1, 0)
            np.testing.assert_array_equal(policy.call_args.args[0], expected)
            self.assertEqual(event['key'], key)
            self.assertEqual(event['model_action'], action)
            self.assertEqual(event['policy'], 'dqn')
            pilot.process(self.rgb, .05)
            self.assertEqual(policy.call_count, 1)

    def test_idle_counter_changes_on_confirmed_moves_and_resets_on_growth(self):
        """Frames repetidos não contam como movimentos; comer zera o contador."""
        policy = Mock(return_value=0)
        pilot = VisualPilot(self.config, self.profile, policy=policy)
        pilot.process(self.rgb, 0)
        initial_offset = pilot.offset
        for tick, x in enumerate((4, 5, 6), start=1):
            eye = {'center_cells': [x+.5+initial_offset[0], 4.5+initial_offset[1]],
                   'direction_candidate': 1, 'movement_axis': 'horizontal'}
            with patch('snake_rl.live._eye_pairs', return_value=[eye]):
                event = pilot.process(self.rgb, tick*.1)
                self.assertEqual(event['idle_steps'], tick)
                self.assertEqual(policy.call_args.args[0][-1], np.float32(tick/360))
                pilot.process(self.rgb, tick*.1+.01)
                self.assertEqual(pilot.idle_steps, tick)
        with patch('snake_rl.live.read_score', return_value={'accepted': True, 'value': 1}), \
             patch('snake_rl.live.inspect_arena', return_value={'food_candidates': [[1, 1]]}):
            event = pilot.process(self.rgb, .4)
        self.assertEqual(event['idle_steps'], 0)
        self.assertEqual(event['body'][0], [7, 4])
        self.assertEqual(policy.call_args.args[0][-1], 0)

    def test_missing_food_and_idle_limit_do_not_call_policy(self):
        """Sem fruta confirmada ou fora do limite do treino, não inventa entrada."""
        policy = Mock(return_value=0)
        pilot = VisualPilot(self.config, self.profile, policy=policy)
        pilot.process(self.rgb, 0)
        pilot.moves, pilot.decision_pending, pilot.food = 1, True, None
        with patch('snake_rl.live.choose_direction', side_effect=AssertionError('BFS indevido')):
            event = pilot._decide({'food_candidates': []}, .1, True, None)
        self.assertEqual(event['status'], 'waiting_for_food')
        self.assertEqual(policy.call_count, 1)
        pilot.idle_steps = 360
        event = pilot._decide({'food_candidates': [[7, 4]]}, .2, True, None)
        self.assertEqual(event['reason'], 'model_idle_limit')
        self.assertEqual(policy.call_count, 1)

    def test_fatal_action_stops_without_substituting_another_player(self):
        """Um erro da rede é registrado como erro da rede, sem mascarar a ação."""
        pilot = VisualPilot(self.config, self.profile, policy=lambda obs: 0)
        pilot.body, pilot.direction = ((9, 4), (8, 4), (7, 4)), 1
        pilot.moves = 6
        with patch('snake_rl.live.choose_direction', side_effect=AssertionError('BFS indevido')):
            event = pilot._decide({'food_candidates': [[1, 1]]}, .1, True, None)
        self.assertEqual(event['reason'], 'model_proposed_collision')
        self.assertEqual(event['model_action'], 0)
        self.assertEqual(event['key'], 'Escape')

    def test_invalid_model_action_stops(self):
        """Não converte silenciosamente valores inválidos em setas."""
        for action in (True, -1, 3, .5, float('nan')):
            pilot = VisualPilot(self.config, self.profile, policy=lambda obs: action)
            self.assertEqual(pilot.process(self.rgb, 0)['reason'], 'invalid_model_action')

    def test_old_square_model_is_rejected_before_opening_browser(self):
        """275 entradas do mapa pequeno não podem usar os pesos de 53 entradas."""
        with self.assertRaisesRegex(ValueError, '10x9'):
            load_google_policy(self.root/'models/dqn-4-seed42-200k.zip')

    def test_compatible_model_is_loaded_without_updating_weights(self):
        """Um modelo retangular salvo mantém hash e escolhas depois do carregamento."""
        import hashlib
        from stable_baselines3 import DQN
        from snake_rl.boards import PRESETS
        from snake_rl.env import SnakeEnv
        env = SnakeEnv(board=PRESETS['google-small'])
        try:
            model = DQN('MlpPolicy', env, buffer_size=16, device='cpu', seed=42)
            model.snake_board = {'width': 10, 'height': 9}
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'model.zip'
                model.save(path)
                original = path.read_bytes()
                policy, metadata = load_google_policy(path)
                obs = encode_observation(env.game.board, ((3, 4), (2, 4), (1, 4)), (7, 4), 1, 0)
                self.assertEqual(policy(obs), int(model.predict(obs, deterministic=True)[0]))
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(metadata['sha256'], hashlib.sha256(original).hexdigest())
                self.assertFalse(metadata['training'])
        finally:
            env.close()

    def test_cli_requires_model_only_for_dqn(self):
        """Argumentos incompatíveis falham antes de importar ou abrir Playwright."""
        for args in (['--agent', 'dqn'], ['--agent', 'cycle', '--model', 'model.zip']):
            with patch('sys.argv', ['snake-google', *args]), patch('sys.stderr'):
                with self.assertRaises(SystemExit) as error:
                    main()
            self.assertEqual(error.exception.code, 2)

    def test_archived_google_actions_match_the_distributed_model(self):
        """Reproduz as decisões reais e confere hash e placar, sem abrir navegador."""
        import gzip
        import hashlib
        from snake_rl.boards import PRESETS
        from snake_rl.google_adapter import action_to_key
        from snake_rl.scoreboard import read_score
        report = json.loads((self.root/'benchmarks/google-dqn-validation.json').read_text())
        model = self.root/'models/dqn-google-small-seed42-200k.zip'
        self.assertEqual(hashlib.sha256(model.read_bytes()).hexdigest(), report['model_sha256'])
        policy, _ = load_google_policy(model)
        for row in report['runs']:
            base = self.root/row['evidence_directory']
            raw = gzip.decompress((base/'events.jsonl.gz').read_bytes())
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row['events_uncompressed_sha256'])
            self.assertEqual(hashlib.sha256((base/'last.jpg').read_bytes()).hexdigest(), row['last_image_sha256'])
            events = [json.loads(line) for line in raw.splitlines()]
            self.assertEqual(len(events), row['summary']['frames'])
            self.assertEqual(events[-1]['reason'], 'model_proposed_collision')
            count = 0
            for event in events:
                if event.get('model_action') is None:
                    continue
                observation = encode_observation(PRESETS['google-small'], event['body'], event['food'],
                                                 event['direction'], event['idle_steps'])
                self.assertEqual(policy(observation), event['model_action'])
                if event.get('key') not in (None, 'Escape'):
                    self.assertEqual(action_to_key(event['direction'], event['model_action']), event['key'])
                count += 1
            self.assertEqual(count, row['model_decisions_reproduced'])
            with Image.open(base/'last.jpg') as image:
                rgb = np.asarray(image.convert('RGB'))
            score = read_score(rgb, self.profile, max_score=87)
            self.assertTrue(score['accepted'])
            self.assertEqual(score['value'], row['summary']['last_confirmed_score'])


if __name__ == '__main__':
    unittest.main()
