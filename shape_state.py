import copy


class ShapeState:
    def __init__(self):
        # basic placeholder parameters
        self.state = {
            'position': {'x': 0.0, 'y': 0.0, 'z': 0.0},
            'rotation_deg': 0.0,
            'scale': 1.0,
            'height': 3.0,
            'floors': 1,
            'floor_height': 3.0,
            'bays': 3,
            'canopy_projection': 1.0,
            'building_use': 'unspecified',
            'orientation': 'south',
            'facade_system': 'standard',
            'footprint_area': 120.0,
            'gfa': 120.0,
            'far': 0.1,
            'site_area': 1200.0,
        }

    def apply_command(self, cmd):
        # cmd expected: {'action': ..., 'params': {...}}
        action = cmd.get('action')
        params = cmd.get('params', {})

        old = copy.deepcopy(self.state)

        if action == 'move':
            dx = params.get('dx', 0)
            dy = params.get('dy', 0)
            dz = params.get('dz', 0)
            self.state['position']['x'] += dx
            self.state['position']['y'] += dy
            self.state['position']['z'] += dz

        elif action == 'rotate':
            angle = params.get('angle_deg', 0)
            self.state['rotation_deg'] = (self.state['rotation_deg'] + angle) % 360

        elif action == 'scale':
            factor = params.get('factor')
            target = params.get('target')
            if factor is not None:
                if target == 'canopy_projection':
                    self.state['canopy_projection'] *= factor
                else:
                    self.state['scale'] *= factor

        elif action == 'height_change':
            delta_pct = params.get('delta_pct')
            delta_abs = params.get('delta_abs')
            if delta_pct is not None:
                self.state['height'] *= (1 + delta_pct)
            elif delta_abs is not None:
                self.state['height'] += delta_abs

        elif action == 'bay_change':
            delta = params.get('delta', 0)
            self.state['bays'] = max(1, int(self.state['bays'] + delta))

        elif action == 'create_building':
            site_area = float(params.get('site_area', self.state['site_area']))
            floors = int(params.get('floors', self.state['floors']))
            height = float(params.get('height', self.state['height']))
            target_far = float(params.get('target_far', 0.5))
            footprint_area = float(params.get('footprint_area', site_area * target_far / max(1, floors)))

            self.state['site_area'] = site_area
            self.state['height'] = height
            self.state['floors'] = floors
            self.state['floor_height'] = height / max(1, floors)
            self.state['footprint_area'] = footprint_area
            self.state['gfa'] = footprint_area * floors
            self.state['far'] = self.state['gfa'] / site_area if site_area else 0
            self.state['building_use'] = params.get('building_use', self.state['building_use'])
            self.state['orientation'] = params.get('orientation', self.state['orientation'])
            self.state['facade_system'] = params.get('facade_system', self.state['facade_system'])

        else:
            raise ValueError(f"unsupported action: {action}")

        self._clamp_state()

        score = self.compute_score(old, self.state)

        return {
            'state': copy.deepcopy(self.state),
            'score': score,
            'geometry_payload': self.to_geometry_payload(),
        }

    def reset(self):
        self.__init__()
        return copy.deepcopy(self.state)

    def _clamp_state(self):
        self.state['scale'] = max(0.1, float(self.state['scale']))
        self.state['height'] = max(0.1, float(self.state['height']))
        self.state['floors'] = max(1, int(self.state['floors']))
        self.state['floor_height'] = round(self.state['height'] / self.state['floors'], 2)
        self.state['bays'] = max(1, int(self.state['bays']))
        self.state['canopy_projection'] = max(0.0, float(self.state['canopy_projection']))
        self.state['site_area'] = max(1.0, float(self.state['site_area']))
        self.state['footprint_area'] = max(1.0, float(self.state['footprint_area']))
        self.state['gfa'] = round(self.state['footprint_area'] * self.state['floors'], 2)
        self.state['far'] = round(self.state['gfa'] / self.state['site_area'], 3)

    def to_geometry_payload(self):
        """
        Adapter boundary for Grasshopper / Rhino.Compute later.

        For now this is only normalized parameter data. A future adapter can
        translate this dict into a Grasshopper definition input payload.
        """
        return {
            'position': copy.deepcopy(self.state['position']),
            'rotation_deg': self.state['rotation_deg'],
            'dimensions': {
                'scale': self.state['scale'],
                'height': self.state['height'],
                'floors': self.state['floors'],
                'floor_height': self.state['floor_height'],
                'bays': self.state['bays'],
                'canopy_projection': self.state['canopy_projection'],
                'footprint_area': self.state['footprint_area'],
            },
            'program': {
                'building_use': self.state['building_use'],
                'orientation': self.state['orientation'],
                'facade_system': self.state['facade_system'],
            },
            'metrics': self.get_metrics(),
        }

    def get_metrics(self):
        return {
            'site_area': round(self.state['site_area'], 2),
            'footprint_area': round(self.state['footprint_area'], 2),
            'gfa': round(self.state['gfa'], 2),
            'far': round(self.state['far'], 3),
            'floors': self.state['floors'],
            'height': round(self.state['height'], 2),
            'floor_height': round(self.state['floor_height'], 2),
        }

    def compute_score(self, before, after):
        # Placeholder scoring: penalize extreme changes and invalid states
        score = 100.0

        # Penalize negative or zero scale/height
        if after['scale'] <= 0:
            score -= 50
        if after['height'] <= 0:
            score -= 50

        # Penalize large moves (sum of absolute delta / 10)
        dx = abs(after['position']['x'] - before['position']['x'])
        dy = abs(after['position']['y'] - before['position']['y'])
        dz = abs(after['position']['z'] - before['position']['z'])
        move_penalty = (dx + dy + dz) / 10.0
        score -= move_penalty

        # Penalize excessive rotation
        rot_delta = abs(after['rotation_deg'] - before['rotation_deg'])
        score -= min(20, rot_delta / 5.0)

        # Penalize bay counts that are small (but enforce >=1)
        if after['bays'] < 2:
            score -= 10

        if after['canopy_projection'] > after['height']:
            score -= 10

        if after['far'] > 2.0:
            score -= 15

        if after['floor_height'] < 2.4 or after['floor_height'] > 5.0:
            score -= 10

        # Keep score within 0-100
        score = max(0, min(100, round(score, 1)))
        return score
