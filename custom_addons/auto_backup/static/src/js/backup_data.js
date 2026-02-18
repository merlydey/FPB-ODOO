odoo.define('backup_data', function (require) {

"use strict";
var ListController = require("web.ListController");
var KanbanController = require("web.KanbanController");
var config = require('web.config');
var core = require('web.core');
var Dialog = require('web.Dialog');
var data = require('web.data');
var framework = require('web.framework');
var pyUtils = require('web.py_utils');
var SampleServer = require('web.SampleServer');
var view_registry = require('web.view_registry');

var QWeb = core.qweb;
var _t = core._t;

var includeDict = {
    renderButtons: function () {
        this._super.apply(this, arguments);
        if (this.modelName === "db.backup.history") {
            var your_btn = this.$buttons.find('button.o_button_backup_data')
            your_btn.on('click', this.proxy('o_button_backup_data'))
        }
    },

    o_button_backup_data: function(){
        this._rpc({
            model: 'db.backup',
            method: 'backup_data',
        }).then(function (result){
            location.reload();
        });
    },
};

ListController.include(includeDict);
});