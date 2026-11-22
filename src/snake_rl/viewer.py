"""Small Tk viewer. Rendering is never part of the training loop."""

import tkinter as tk

from snake_rl.cli import make_policy
from snake_rl.env import SnakeEnv


class Viewer:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.env = SnakeEnv(args.size)
        self.seed = args.seed
        self.paused = False
        self.timer = None
        self.cell = max(4, min(64, 560 // args.size))
        self.margin = 16
        root.title("Snake RL Lab")
        root.configure(bg="#101827")
        root.resizable(False, False)
        tk.Label(root, text="SNAKE / RL LAB", font=("Segoe UI", 20, "bold"),
                 bg="#101827", fg="#e9f2ff").pack(padx=20, pady=(18, 3))
        subtitle = {"cycle": "Ciclo seguro | estrategia programada",
                    "random": "Aleatorio | referencia inicial",
                    "dqn": "DQN | rede neural treinada"}[args.agent]
        tk.Label(root, text=subtitle, font=("Segoe UI", 11),
                 bg="#101827", fg="#9caec7").pack()
        extent = args.size * self.cell + 2 * self.margin
        self.canvas = tk.Canvas(root, width=extent, height=extent,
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
        self.policy = make_policy(self.args.agent, self.env, self.seed, self.args.model)
        self.obs, _ = self.env.reset(seed=self.seed)
        self.draw()

    def toggle_pause(self, event=None):
        self.paused = not self.paused
        self.draw()

    def restart(self, event=None):
        self.seed += 1
        self._reset()

    def tick(self):
        if not self.paused and not self.env.game.done:
            self.obs, *_ = self.env.step(self.policy(self.obs))
            self.draw()
        self.timer = self.root.after(max(1, 1000 // self.args.fps), self.tick)

    def draw(self):
        c, g = self.canvas, self.env.game
        c.delete("all")
        for y in range(g.size):
            for x in range(g.size):
                self._cell(x, y, "#192538", inset=1)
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
        self.status.configure(text=f"Frutas: {g.score}   Ocupacao: {len(g.snake)}/{g.size**2}"
                                   f"   Passos: {g.steps}\n{outcome} | Seed: {self.seed}")

    def _cell(self, x, y, color, inset):
        left, top = self.margin + x * self.cell, self.margin + y * self.cell
        self.canvas.create_rectangle(left + inset, top + inset,
                                     left + self.cell - inset, top + self.cell - inset,
                                     fill=color, outline="")

    def close(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.env.close()
        self.root.destroy()


def watch(args):
    root = tk.Tk()
    viewer = Viewer(root, args)
    viewer.tick()
    root.mainloop()
