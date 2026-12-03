angular.module('beamng.apps')
.directive('hyundaiMatrixCondition', ['StreamsManager', function (StreamsManager) {
  var COMPONENTS = [
    ['engine', 'Motor'], ['turbo', 'Turbo VGT'], ['inject', 'Inyectores'], ['clutch', 'Embrague'],
    ['gearbox', 'Caja de cambios'], ['cooling', 'Refrigeracion'], ['mounts', 'Soportes motor'],
    ['shock_F', 'Amortig. delant.'], ['shock_R', 'Amortig. tras.'], ['spring', 'Muelles'],
    ['bushing', 'Silentblocks'], ['steering', 'Direccion'], ['brakes', 'Frenos'], ['exhaust', 'Escape'],
    ['battery', 'Bateria']
  ];
  return {
    template:
      '<div style="font-family: sans-serif; font-size: 12px; color: #eee; background: rgba(20,22,26,0.82); ' +
      'padding: 8px; height: 100%; box-sizing: border-box; overflow-y: auto;">' +
      '  <div style="font-weight: bold; font-size: 13px; margin-bottom: 4px;">Hyundai Matrix - Estado</div>' +
      '  <div ng-if="!data.present" style="opacity: 0.7;">Sin datos (este vehiculo no es un Matrix)</div>' +
      '  <div ng-if="data.present">' +
      '    <div>Cuentakilometros: <b>{{ data.km | number:0 }} km</b> (viaje {{ data.trip | number:1 }} km)</div>' +
      '    <div>Antiguedad: {{ data.age | number:1 }} anos &nbsp; Oxido: {{ data.rust * 100 | number:0 }} %</div>' +
      '    <div>Aceite: <b ng-style="{color: data.oilFrac < 0.55 ? \'#ff6b5e\' : \'#9be39b\'}">{{ data.oil | number:2 }} L</b> / {{ data.oilCap | number:1 }} L</div>' +
      '    <div style="margin: 6px 0 2px 0; font-weight: bold;">Componentes</div>' +
      '    <div ng-repeat="c in data.comps" style="display: flex; align-items: center; margin: 2px 0;">' +
      '      <div style="width: 105px;">{{ c.label }}</div>' +
      '      <div style="flex: 1; height: 9px; background: #333; border-radius: 3px; overflow: hidden;">' +
      '        <div ng-style="{width: (c.h * 100) + \'%\', background: c.color, height: \'100%\'}"></div>' +
      '      </div>' +
      '      <div style="width: 38px; text-align: right;">{{ c.h * 100 | number:0 }}%</div>' +
      '    </div>' +
      '    <div ng-if="data.faults > 0" style="margin-top: 6px; color: #ffb35e;">Averias: {{ data.faultText }}</div>' +
      '  </div>' +
      '</div>',
    replace: true,
    restrict: 'EA',
    link: function (scope, element, attrs) {
      var streamsList = ['electrics'];
      StreamsManager.add(streamsList);
      scope.data = { present: false, comps: [] };
      scope.$on('$destroy', function () { StreamsManager.remove(streamsList); });
      function color(h) {
        if (h > 0.7) return '#5fd35f';
        if (h > 0.4) return '#e8d24a';
        if (h > 0.2) return '#f39a3c';
        return '#e8473c';
      }
      scope.$on('streamsUpdate', function (event, streams) {
        var e = streams.electrics;
        if (!e || e.matrix_km === undefined) { scope.$evalAsync(function () { scope.data.present = false; }); return; }
        scope.$evalAsync(function () {
          var d = scope.data;
          d.present = true;
          d.km = e.matrix_km;
          d.trip = e.matrix_tripkm || 0;
          d.age = e.matrix_age || 0;
          d.rust = e.matrix_rust || 0;
          d.oil = e.matrix_oil || 0;
          d.oilCap = e.matrix_oilcap || 1;
          d.oilFrac = d.oil / d.oilCap;
          d.faults = e.matrix_faults || 0;
          d.faultText = e.matrix_faulttext || '';
          d.comps = COMPONENTS.map(function (c) {
            var h = e['matrix_h_' + c[0]];
            if (h === undefined) h = 1;
            return { label: c[1], h: h, color: color(h) };
          });
        });
      });
    }
  };
}]);
