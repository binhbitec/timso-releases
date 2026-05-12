function doPost(e) {
  try {
    var data = JSON.parse(e.postData.contents);
    var action = data.action; // "check", "activate", "deactivate"
    var key = data.key;
    var machineId = data.machineId;
    
    // ... Khởi tạo sheet và tìm dòng chứa key ...
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
    var values = sheet.getDataRange().getValues();
    var rowIndex = -1;
    
    for (var i = 1; i < values.length; i++) {
      if (values[i][0] == key) {
        rowIndex = i + 1; // getRange is 1-indexed
        break;
      }
    }
    
    if (rowIndex == -1) {
      return ContentService.createTextOutput(JSON.stringify({success: false, error: "Key không tồn tại"}))
        .setMimeType(ContentService.MimeType.JSON);
    }
    
    var currentMachineId = values[rowIndex - 1][1]; // Cột B: Machine ID
    var status = values[rowIndex - 1][2]; // Cột C: Status (Active/Inactive)
    // ... các cột khác ...

    if (action === "deactivate") {
      if (currentMachineId !== machineId) {
        return ContentService.createTextOutput(JSON.stringify({success: false, error: "Máy tính này không khớp với máy đã đăng ký key."}))
          .setMimeType(ContentService.MimeType.JSON);
      }
      
      // Xóa machine ID và đặt trạng thái về Inactive
      sheet.getRange(rowIndex, 2).setValue(""); // Clear Machine ID
      sheet.getRange(rowIndex, 3).setValue("Inactive"); // Set Status
      
      return ContentService.createTextOutput(JSON.stringify({success: true, message: "Hủy kích hoạt thành công."}))
        .setMimeType(ContentService.MimeType.JSON);
    }
    
    // ... các action khác (check, activate) giữ nguyên ...
    
  } catch(err) {
    return ContentService.createTextOutput(JSON.stringify({success: false, error: err.toString()}))
      .setMimeType(ContentService.MimeType.JSON);
  }
}
