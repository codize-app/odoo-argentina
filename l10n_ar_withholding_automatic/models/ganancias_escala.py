from odoo import api, models, _
from odoo.exceptions import ValidationError


class GananciasEscala(models.Model):
    _inherit = 'afip.tabla_ganancias.escala'

    @api.model
    def _tramo_ganancias(self, codigo, base):
        domain = [('importe_desde', '<=', base)]
        if codigo == '119':
            domain += [('cod_regimen', '=', '119')]
            # El Excel representa "en adelante" con 999999999.
            domain += ['|', ('importe_hasta', '>', base), '&',
                       ('importe_desde', '=', 852000), ('importe_hasta', '=', 999999999)]
        else:
            domain += [('cod_regimen', '=', False), ('importe_hasta', '>', base)]
        return self.search(domain, order='importe_desde desc, id', limit=1)

    @api.model
    def _adoptar_tramos_119(self, inicios):
        # Reusar la carga manual antes de que XML cree o actualice filas.
        module = 'l10n_ar_withholding_automatic'
        data = self.env['ir.model.data']
        seen = set()
        for row in self.search([('cod_regimen', '=', '119')]):
            start = row.importe_desde
            if start not in inicios or start in seen:
                raise ValidationError(_('Revise la escala 119: inicio duplicado o inesperado (%s).') % start)
            seen.add(start)
            name = 'escala_119_%d' % start
            ext = data.search([('module', '=', module), ('name', '=', name)])
            if ext and (ext.model != self._name or ext.res_id != row.id):
                raise ValidationError(_('El identificador %s corresponde a otra fila.') % name)
            owners = data.search([('model', '=', self._name), ('res_id', '=', row.id),
                                  ('module', 'not in', [module, '__export__'])], limit=1)
            other = data.search_count([('model', '=', self._name), ('res_id', '=', row.id),
                                       ('module', '=', module), ('name', '!=', name)])
            if owners or other:
                raise ValidationError(_('El tramo %s tiene otra referencia de módulo; revise la configuración.') % start)
            if not ext:
                data.create({'module': module, 'name': name, 'model': self._name,
                             'res_id': row.id, 'noupdate': False})
        for start in set(inicios) - seen:
            existing = self.env.ref('%s.escala_119_%d' % (module, start), raise_if_not_found=False)
            if existing:
                raise ValidationError(_('El identificador del tramo %s ya pertenece a otro registro.') % start)
