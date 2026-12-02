"""Janela Tkinter para observar agentes; o treinamento não passa por este módulo.

FPS controla apenas a velocidade da demonstração, sem alterar as regras.
A janela executa inferência do modelo salvo, sem atualizar seus pesos.
"""

import tkinter as tk

from snake_rl.cli import make_policy
from snake_rl.env import SnakeEnv


class Viewer:
    """Mantém uma partida, desenha seu estado e trata teclado e temporizador."""

    def __init__(self, root, args):
        """Monta a janela, associa os atalhos e prepara a primeira partida."""
        self.root, self.args = root, args
        self.env = SnakeEnv(args.size, board=getattr(args, "board", None))
        self.board = self.env.game.board
        self.seed = args.seed
        self.episode = 1
        self.paused = False
        self.timer = None
        # Ajusta as células ao tabuleiro para limitar a área gráfica usual.
        self.cell = max(4, min(64, 560 // max(self.board.width, self.board.height)))
        self.margin = 16
        root.title("Snake RL Lab")
        root.configure(bg="#101827")
        root.resizable(False, False)
        tk.Label(root, text="SNAKE / RL LAB", font=("Segoe UI", 20, "bold"),
                 bg="#101827", fg="#e9f2ff").pack(padx=20, pady=(18, 3))
        subtitle = {"cycle": "Ciclo seguro | sem treinamento",
                    "shortcut": "Ciclo com atalhos | sem treinamento",
                    "random": "Aleatorio | sem treinamento",
                    "dqn": "DQN | executando modelo salvo"}[args.agent]
        subtitle += f"\n{self.board.preset or 'Personalizado'} | {self.board.width} x {self.board.height}"
        tk.Label(root, text=subtitle, font=("Segoe UI", 11),
                 bg="#101827", fg="#9caec7").pack()
        self.canvas = tk.Canvas(root, width=self.board.width * self.cell + 2 * self.margin,
                                height=self.board.height * self.cell + 2 * self.margin,
                                bg="#101827", highlightthickness=0)
        self.canvas.pack(padx=12, pady=12)
        self.status = tk.Label(root, font=("Segoe UI", 11), bg="#101827", fg="#e9f2ff")
        self.status.pack()
        tk.Label(root, text="ESPACO: pausar    R: nova partida    ESC: fechar",
                 font=("Segoe UI", 9), bg="#101827", fg="#9caec7").pack(pady=(8, 18))
        root.bind("<space>", self.toggle_pause)
        root.bind("r", self.restart)
        root.bind("<Escape>", lambda event: self.close())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._reset()

    def _reset(self):
        """Recria o jogador e reinicia o ambiente com a seed selecionada.

        No modo DQN, esta implementação simples recarrega o modelo a cada
        reinício; isso não treina nem altera o arquivo salvo.
        """
        self.policy = make_policy(self.args.agent, self.env, self.seed, self.args.model)
        self.obs, _ = self.env.reset(seed=self.seed)
        self.draw()

    def toggle_pause(self, event=None):
        """Alterna a pausa; event é fornecido pelo atalho de teclado do Tk."""
        self.paused = not self.paused
        self.draw()

    def restart(self, event=None):
        """Avança a seed para mostrar outra partida, preservando a pausa atual."""
        self.seed += 1
        self.episode += 1
        self._reset()

    def tick(self):
        """Executa no máximo um movimento e agenda a próxima atualização."""
        if not self.paused and not self.env.game.done:
            self.obs, *_ = self.env.step(self.policy(self.obs))
            self.draw()
        # after devolve o controle ao Tk: a janela continua respondendo ao teclado
        # e ao fechamento. Não usamos um while bloqueante nem sleep na interface.
        self.timer = self.root.after(max(1, 1000 // self.args.fps), self.tick)

    def draw(self):
        """Redesenha o tabuleiro e as métricas sem mudar o estado do jogo."""
        c, g = self.canvas, self.env.game
        c.delete("all")
        for y in range(g.height):
            for x in range(g.width):
                self._cell(x, y, "#192538", inset=1)
        # Corpo primeiro; a cabeça recebe destaque por cima da mesma célula.
        for x, y in reversed(g.snake):
            self._cell(x, y, "#35bc91", inset=3)
        x, y = g.snake[0]
        self._cell(x, y, "#a5f5bf", inset=3)
        if g.food is not None:
            x, y = g.food
            left, top = self.margin + x * self.cell, self.margin + y * self.cell
            pad = self.cell * 0.26
            c.create_oval(left + pad, top + pad, left + self.cell - pad,
                          top + self.cell - pad, fill="#ffac69", outline="")
        outcome = {"win": "VITORIA", "wall": "Colisao na parede", "body": "Colisao no corpo",
                   "timeout": "Limite sem comer", "playing": "Jogando"}[g.reason]
        if self.paused:
            outcome += " | PAUSADO"
        self.status.configure(text=f"Frutas: {g.score}   Ocupacao: {len(g.snake)}/{g.board.area}"
                                   f"   Movimentos: {g.steps}\n{outcome} | Partida {self.episode}"
                                   f"\nSeed do sorteio: {self.seed} (nao conta treinos)")

    def _cell(self, x, y, color, inset):
        """Converte coordenadas do jogo em pixels; inset cria o espaço interno."""
        left, top = self.margin + x * self.cell, self.margin + y * self.cell
        self.canvas.create_rectangle(left + inset, top + inset,
                                     left + self.cell - inset, top + self.cell - inset,
                                     fill=color, outline="")

    def close(self):
        """Cancela o próximo callback antes de destruir a janela."""
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.env.close()
        self.root.destroy()


def watch(args):
    """Inicia o laço de eventos gráfico até o usuário fechar a janela."""
    root = tk.Tk()
    viewer = Viewer(root, args)
    viewer.tick()
    root.mainloop()
