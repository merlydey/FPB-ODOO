odoo.define('purchase_tmp_sync_fpb', function (require) {

"use strict";
var FormView = require('web.FormView');
var FormController = require("web.FormController");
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
        if (this.modelName === "purchase.order.fpb") {
            var your_btn = this.$buttons.find('button.o_kanban_button_sync')
            your_btn.on('click', this.proxy('o_kanban_button_sync'))
        }
    },

    o_kanban_button_sync: function(){
        this._rpc({
            model: 'purchase.tmp.sync.fpb',
            method: 'get_act_id',
        }).then(function (result){
            location.href = result;
        });
    }
};

FormController.include(includeDict);
});