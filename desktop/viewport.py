"""Interactive MuJoCo rendering using the original STL meshes."""

from collections.abc import Iterable

import mujoco as mj
import numpy as np
from OpenGL.GL import GL_RENDERER, glGetString
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from simulation.course_layout import COURSE_SCENE, FINISH_M
from simulation.lift_layout import LIFT_SCENE
from simulation.terrain_layout import TERRAIN_SCENE


def image_from_rgb(pixels: np.ndarray) -> QImage:
    rgb = np.ascontiguousarray(pixels)
    height, width, _ = rgb.shape
    return QImage(rgb.data, width, height, rgb.strides[0], QImage.Format.Format_RGB888).copy()


def close_render_context(renderer: mj.Renderer) -> None:
    # MuJoCo 3.10 closes the window first. Release GL objects while their own context is current.
    if renderer._gl_context is not None and renderer._mjr_context is not None:
        renderer._gl_context.make_current()
        renderer._mjr_context.free()
        renderer._mjr_context = None
    renderer.close()


class Viewport(QWidget):
    def __init__(self, *, width: int = 960, height: int = 640) -> None:
        super().__init__()
        self.setMinimumSize(420, 345)
        self.image = QImage()
        self.previous: QPointF | None = None
        self.mouse_play = None
        self.pointer: QPointF | None = None
        self.play_drag = None
        self.play_tip = None
        self.rendered_data = None
        self.renderer: mj.Renderer | None = None
        self.buffer_width, self.buffer_height = width, height
        self.camera = mj.MjvCamera()
        self.zoom_limit = 7.
        self.options = mj.MjvOption()
        self.options.geomgroup[3] = 0  # Collision hulls, not the visual meshes.
        self.follow = True
        self.open_shell = False
        self.explosion = 0.0
        self.shells: set[int] = set()

    def use(self, twin, *, samples: int = 4) -> None:
        self.close_renderer()
        self.cancel_pointer()
        self.rendered_data = None
        self.pointer = None
        self.twin = twin
        self.model = model = twin.model
        model.vis.global_.offwidth = self.buffer_width
        model.vis.global_.offheight = self.buffer_height
        model.vis.quality.offsamples = samples
        self.renderer = mj.Renderer(model, height=self.buffer_height, width=self.buffer_width,
                                    max_geom=max(10000, model.ngeom + 128))
        name = glGetString(GL_RENDERER)
        self.renderer_name = name.decode() if name else "Renderer OpenGL sconosciuto"
        print(f"Renderer Studio: {self.renderer_name}")
        self.visual = mj.MjData(model)
        self.previous_qpos = twin.data.qpos.copy()
        self.previous_time = twin.data.time
        self.pose_delta = np.empty(model.nv)
        self.shells = set()
        for geom in twin.visual_geoms:
            mesh = model.mesh(model.geom_dataid[geom]).name
            if "shell" in mesh:
                self.shells.add(int(geom))
        self.recenter()

    def remember_pose(self, data: mj.MjData) -> None:
        self.previous_qpos[:] = data.qpos
        self.previous_time = data.time

    def between_steps(self, current: mj.MjData, fraction: float) -> mj.MjData:
        # A separate MjData keeps visual interpolation out of policy and contact calculations.
        mj.mj_differentiatePos(self.model, self.pose_delta, 1.0, self.previous_qpos, current.qpos)
        self.visual.qpos[:] = self.previous_qpos
        mj.mj_integratePos(self.model, self.visual.qpos, self.pose_delta, fraction)
        self.visual.time = self.previous_time + fraction * (current.time - self.previous_time)
        mj.mj_fwdPosition(self.model, self.visual)
        return self.visual

    def close_renderer(self) -> None:
        if self.renderer is not None:
            close_render_context(self.renderer)
            self.renderer = None

    def recenter(self) -> None:
        if self.twin.scene_name == LIFT_SCENE:
            self.follow = False
            self.camera.lookat[:] = 0.042, 0.0, 0.128
            self.camera.azimuth, self.camera.elevation, self.camera.distance = 127, -18, 0.46
            return
        self.follow = True
        self.camera.lookat[:] = self.twin.data.xpos[self.twin.trunk] + self.follow_offset()
        self.camera.azimuth = 139
        self.camera.elevation = -16
        self.camera.distance = 0.88 if self.twin.scene_name == COURSE_SCENE else 0.60
        if self.twin.scene_name == TERRAIN_SCENE:
            self.camera.azimuth, self.camera.elevation, self.camera.distance = 156, -24, .81

    def follow_offset(self) -> tuple[float, float, float]:
        return (0.13 if self.twin.scene_name == COURSE_SCENE else 0.0, 0.0, 0.025)

    def show_course(self) -> None:
        self.follow = False
        self.camera.lookat[:] = FINISH_M / 2, 0.0, 0.025
        self.camera.azimuth = 104
        self.camera.elevation = -58
        self.camera.distance = 2.36

    def show_terrain(self) -> None:
        self.follow = False
        self.camera.lookat[:] = 1.01, 0, .018
        self.camera.azimuth, self.camera.elevation, self.camera.distance = 0, -66, 2.85

    def render_image(self, data, *, inspection=False, push_direction: np.ndarray | None = None) -> QImage:
        self.update_scene(data)
        if inspection and (self.open_shell or self.explosion):
            self._apply_exploded_view(data)
        if push_direction is not None:
            self.draw_push_arrow(data, push_direction)
        return image_from_rgb(self.renderer.render())

    def update_scene(self, data: mj.MjData) -> None:
        if self.follow:
            self.camera.lookat[:] = data.xpos[self.twin.trunk] + self.follow_offset()
        self.renderer.update_scene(data, camera=self.camera, scene_option=self.options)

    def render_grid_tiles(self, states: Iterable[mj.MjData], start: int, columns: int, tile: tuple[int, int],
                          *, dense: bool) -> None:
        """Render a slice of a coherent batch into the shared offscreen buffer."""
        renderer = self.renderer
        renderer._gl_context.make_current()
        context = renderer._mjr_context
        width, height = tile
        lookat, follow = self.camera.lookat.copy(), self.follow
        flags = renderer.scene.flags
        effects = [int(mj.mjtRndFlag.mjRND_SHADOW), int(mj.mjtRndFlag.mjRND_REFLECTION)]
        original_flags = flags[effects].copy()
        try:
            self.follow = True
            if dense:
                flags[effects] = 0
            for index, state in enumerate(states, start):
                x, y = (index % columns) * width, (index // columns) * height
                self.update_scene(state)
                mj.mjr_render(mj.MjrRect(x, y, width, height), renderer.scene, context)
        finally:
            flags[effects] = original_flags
            self.camera.lookat[:] = lookat
            self.follow = follow

    def read_grid(self, columns: int, count: int, tile: tuple[int, int]) -> list[QImage]:
        renderer = self.renderer
        renderer._gl_context.make_current()
        width, height = tile
        rows = (count + columns - 1) // columns
        pixels = np.empty((rows * height, columns * width, 3), dtype=np.uint8)
        mj.mjr_readPixels(pixels, None, mj.MjrRect(0, 0, columns * width, rows * height), renderer._mjr_context)
        images = []
        for index in range(count):
            x, y = (index % columns) * width, (index // columns) * height
            images.append(image_from_rgb(pixels[y:y + height, x:x + width][::-1]))
        return images

    def render(self, data, *, inspection=False, push_direction: np.ndarray | None = None) -> None:
        self.image = self.render_image(data, inspection=inspection, push_direction=push_direction)
        self.rendered_data = data
        self.update()

    def draw_push_arrow(self, data: mj.MjData, direction: np.ndarray) -> None:
        scene = self.renderer.scene
        if scene.ngeom >= scene.maxgeom:
            return
        center = data.xipos[self.twin.trunk]
        arrow = scene.geoms[scene.ngeom]
        tip = mj.mjtGeom.mjGEOM_ARROW
        mj.mjv_initGeom(arrow, tip, np.zeros(3), np.zeros(3), np.eye(3).ravel(),
                        np.array([1.0, 0.58, 0.13, 1.0], dtype=np.float32))
        mj.mjv_connector(arrow, tip, 0.008, center - 0.19 * direction, center - 0.035 * direction)
        arrow.category = mj.mjtCatBit.mjCAT_DECOR
        scene.ngeom += 1

    def _apply_exploded_view(self, data) -> None:
        origin = data.xpos[self.twin.trunk]
        for render_index in range(self.renderer.scene.ngeom):
            entry = self.renderer.scene.geoms[render_index]
            if entry.objtype != mj.mjtObj.mjOBJ_GEOM or entry.objid < 0:
                continue
            if entry.objid in self.shells and self.open_shell:
                # Move only the render copy. Physics, contact and sensor frames stay intact.
                entry.pos[:] = [0.0, 0.0, -100.0]
            elif entry.objid in self.twin.visual_geoms:
                entry.pos[:] += self.explosion * (entry.pos - origin)

    def picture_rect(self) -> QRectF:
        scaled = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return QRectF((self.width() - scaled.width()) / 2, (self.height() - scaled.height()) / 2,
                      scaled.width(), scaled.height())

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#121b25"))
        if self.image.isNull():
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # Preserve perspective when the window is resized.
        painter.drawImage(self.picture_rect(), self.image)
        if self.play_drag is not None:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor("#ffd3a0"), 2))
            origin, _ = self.play_drag
            painter.drawEllipse(origin, 6, 6)
            painter.drawLine(origin, self.play_tip)

    def set_mouse_play(self, action) -> None:
        if self.mouse_play != action:
            self.mouse_play = action
            self.cancel_pointer()

    def track_pointer(self, active: bool) -> None:
        if self.hasMouseTracking() != active:
            self.setMouseTracking(active)
        if not active:
            self.pointer = None

    def target_under_cursor(self, eye: np.ndarray, forward: np.ndarray) -> np.ndarray | None:
        if self.pointer is None or self.previous is not None or self.play_drag is not None:
            return None
        ray = self.screen_ray(self.pointer)
        if ray is None:
            return None
        position, direction = ray
        view_forward = self.renderer.scene.camera[0].forward
        depth = max(.08, np.dot(eye - position, view_forward))
        screen_point = position + direction * depth
        return screen_point + .24 * forward

    def screen_ray(self, point: QPointF) -> tuple[np.ndarray, np.ndarray] | None:
        if self.renderer is None or self.rendered_data is None or self.image.isNull():
            return None
        bounds = self.picture_rect()
        if not bounds.contains(point):
            return None
        camera = self.renderer.scene.camera[0]
        position = np.asarray(camera.pos, dtype=float)
        view_forward = np.asarray(camera.forward, dtype=float)
        up = np.asarray(camera.up, dtype=float)
        right = np.cross(view_forward, up)
        x = 2 * (point.x() - bounds.left()) / bounds.width() - 1
        y = 1 - 2 * (point.y() - bounds.top()) / bounds.height()
        height = camera.frustum_top - camera.frustum_bottom
        frustum_x = camera.frustum_center + x * height * self.buffer_width / (2 * self.buffer_height)
        frustum_y = (camera.frustum_top + camera.frustum_bottom + y * height) / 2
        ray = view_forward * camera.frustum_near + frustum_x * right + frustum_y * up
        return position, ray / camera.frustum_near

    def floor_point(self, point: QPointF) -> np.ndarray | None:
        ray = self.screen_ray(point)
        if ray is None:
            return None
        origin, direction = ray
        if direction[2] >= -.0001 or origin[2] <= 0:
            return None
        return (origin - origin[2] / direction[2] * direction)[:2]

    def cancel_pointer(self) -> None:
        self.previous = None
        self.play_drag = self.play_tip = None
        self.unsetCursor()
        self.update()

    def hideEvent(self, event) -> None:
        self.cancel_pointer()
        self.pointer = None
        super().hideEvent(event)

    def leaveEvent(self, event) -> None:
        self.pointer = None
        super().leaveEvent(event)

    def hits_robot(self, point: QPointF) -> bool:
        if self.renderer is None or self.rendered_data is None or self.image.isNull():
            return False
        bounds = self.picture_rect()
        if not bounds.contains(point):
            return False
        x = (point.x() - bounds.left()) / bounds.width()
        y = 1 - (point.y() - bounds.top()) / bounds.height()
        geom, flex, skin = (np.empty(1, dtype=np.int32) for _ in range(3))
        body = mj.mjv_select(self.model, self.rendered_data, self.options, bounds.width() / bounds.height(),
                             x, y, self.renderer.scene, np.empty(3), geom, flex, skin)
        return body > 0 and geom[0] in self.twin.visual_geoms

    def mousePressEvent(self, event) -> None:
        if (self.mouse_play is not None and event.button() == Qt.MouseButton.LeftButton
                and self.hits_robot(event.position())):
            forward = np.array(self.renderer.scene.camera[0].forward, dtype=float)
            forward[2] = 0
            forward /= np.linalg.norm(forward)
            self.play_drag = (event.position(), forward)
            self.play_tip = event.position()
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.update()
            return
        self.previous = event.position()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self, event) -> None:
        if self.play_drag is not None and event.button() == Qt.MouseButton.LeftButton:
            origin, forward = self.play_drag
            delta = event.position() - origin
            action = self.mouse_play
            self.cancel_pointer()
            if delta.manhattanLength() < 9:
                action(None)
            else:
                right = np.cross(forward, (0, 0, 1))
                action(delta.x() * right - delta.y() * forward)
        else:
            self.cancel_pointer()

    def mouseMoveEvent(self, event) -> None:
        if self.hasMouseTracking():
            self.pointer = event.position()
        if self.play_drag is not None:
            self.play_tip = event.position()
            self.update()
            return
        if self.previous is None:
            return
        delta = event.position() - self.previous
        self.previous = event.position()
        if event.buttons() & Qt.MouseButton.RightButton:
            self.follow = False
            theta = np.radians(self.camera.azimuth)
            right = np.array([-np.sin(theta), np.cos(theta), 0])
            self.camera.lookat[:] += (-right * delta.x() + [0, 0, delta.y()]) * self.camera.distance / 700
        else:
            self.camera.azimuth -= delta.x() * 0.50
            self.camera.elevation = np.clip(self.camera.elevation + delta.y() * 0.5, -85, 85)

    def wheelEvent(self, event) -> None:
        self.camera.distance = float(np.clip(self.camera.distance * (0.999 ** event.angleDelta().y()),
                                             .17, self.zoom_limit))
        event.accept()
